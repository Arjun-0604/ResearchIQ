import json
import asyncio
import logging
from datetime import datetime, timezone
from typing import Optional
from fastapi import HTTPException, status
from bson import ObjectId
from app.database.mongodb import get_database
from app.ai import graph
from app.utils.validation import validate_object_id

logger = logging.getLogger(__name__)

# In-memory listener queues for real-time task event streaming
_task_listeners: dict[str, list[asyncio.Queue]] = {}

STEP_MAPPING = {
    "analyze_query": (1, "Understanding question & query analysis"),
    "retrieve_documents": (2, "Searching vector store documents"),
    "web_research": (3, "Gathering cross-document & web evidence"),
    "collect_evidence": (4, "Aggregating cross-source evidence"),
    "generate_answer": (5, "Synthesizing multi-agent insights"),
    "verify_citations": (6, "Checking citations & source veracity"),
    "finalize_answer": (7, "Generating final structured research report"),
}


def register_task_listener(task_id: str) -> asyncio.Queue:
    queue = asyncio.Queue()
    if task_id not in _task_listeners:
        _task_listeners[task_id] = []
    _task_listeners[task_id].append(queue)
    return queue


def unregister_task_listener(task_id: str, queue: asyncio.Queue):
    if task_id in _task_listeners:
        if queue in _task_listeners[task_id]:
            _task_listeners[task_id].remove(queue)
        if not _task_listeners[task_id]:
            del _task_listeners[task_id]


async def _broadcast_task_event(task_id: str, event_data: dict):
    if task_id in _task_listeners:
        for q in _task_listeners[task_id]:
            await q.put(event_data)


async def _execute_research_job(task_id_str: str, question: str, user_id: str, document_ids: list[str]):
    db = get_database()
    task_oid = ObjectId(task_id_str)

    def on_step_callback(node_name: str, node_output: dict):
        step_idx, step_label = STEP_MAPPING.get(node_name, (0, node_name))
        event = {
            "task_id": task_id_str,
            "node": node_name,
            "step_index": step_idx,
            "step_label": step_label,
            "status": node_output.get("status", "running"),
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        # Schedule broadcast on event loop
        asyncio.create_task(_broadcast_task_event(task_id_str, event))
        # Update DB async
        asyncio.create_task(db.research_tasks.update_one(
            {"_id": task_oid},
            {"$set": {
                "step_index": step_idx,
                "current_step": step_label,
                "updated_at": datetime.now(timezone.utc)
            }}
        ))

    try:
        res = await graph.run_research(
            question=question,
            user_id=user_id,
            document_ids=document_ids,
            on_step_callback=on_step_callback
        )
        now = datetime.now(timezone.utc)
        await db.research_tasks.update_one(
            {"_id": task_oid},
            {"$set": {
                "status": "complete",
                "step_index": 7,
                "current_step": "Research complete",
                "result": res,
                "updated_at": now
            }}
        )
        await _broadcast_task_event(task_id_str, {
            "task_id": task_id_str,
            "status": "complete",
            "step_index": 7,
            "step_label": "Research complete",
            "result": res,
            "timestamp": now.isoformat()
        })
    except Exception as e:
        logger.error(f"Research task {task_id_str} failed: {e}")
        now = datetime.now(timezone.utc)
        await db.research_tasks.update_one(
            {"_id": task_oid},
            {"$set": {
                "status": "failed",
                "error": str(e),
                "updated_at": now
            }}
        )
        await _broadcast_task_event(task_id_str, {
            "task_id": task_id_str,
            "status": "failed",
            "error": str(e),
            "timestamp": now.isoformat()
        })


async def start_research(user_id: str, question: str, document_ids: list[str], mode: str) -> dict:
    db = get_database()
    now = datetime.now(timezone.utc)
    user_oid = validate_object_id(user_id, "user ID")

    valid_doc_ids = []
    if document_ids:
        for did in document_ids:
            valid_doc_ids.append(validate_object_id(did, "document ID", status_code=status.HTTP_400_BAD_REQUEST, error_detail=f"Invalid document ID format: {did}"))

    task = {
        "user_id": user_oid,
        "question": question,
        "document_ids": valid_doc_ids,
        "mode": mode,
        "status": "running",
        "step_index": 0,
        "current_step": "Query received",
        "created_at": now,
        "updated_at": now
    }

    result = await db.research_tasks.insert_one(task)
    task_id = result.inserted_id
    task_id_str = str(task_id)

    # Launch research job asynchronously so real progress events stream to client
    asyncio.create_task(_execute_research_job(
        task_id_str=task_id_str,
        question=question,
        user_id=user_id,
        document_ids=[str(did) for did in valid_doc_ids]
    ))

    task["id"] = task_id_str
    task["user_id"] = str(user_oid)
    task["document_ids"] = [str(did) for did in valid_doc_ids]
    del task["_id"]
    return task


async def get_research_list(user_id: str) -> list:
    db = get_database()
    user_oid = validate_object_id(user_id, "user ID")
    cursor = db.research_tasks.find({"user_id": user_oid}).sort("created_at", -1)
    tasks = await cursor.to_list(length=None)
    res = []
    for t in tasks:
        t["id"] = str(t["_id"])
        t["user_id"] = str(t["user_id"])
        t["document_ids"] = [str(did) for did in t.get("document_ids", [])]
        del t["_id"]
        res.append(t)
    return res


async def get_research(research_id: str, user_id: str) -> dict:
    db = get_database()
    task_oid = validate_object_id(research_id, "research ID", status_code=status.HTTP_404_NOT_FOUND, error_detail="Research task not found")
    task = await db.research_tasks.find_one({"_id": task_oid})
    if not task:
        raise HTTPException(status_code=404, detail="Research task not found")
    if str(task["user_id"]) != user_id:
        raise HTTPException(status_code=403, detail="Forbidden")
    task["id"] = str(task["_id"])
    task["user_id"] = str(task["user_id"])
    task["document_ids"] = [str(did) for did in task.get("document_ids", [])]
    del task["_id"]
    return task
