import json
import asyncio
import logging
from datetime import datetime, timezone
from typing import Optional
from fastapi import HTTPException, status
from sqlalchemy import select

from app.database.sqlite import session_scope
from app.database.models import ResearchTask, Document
from app.ai import graph
from app.utils.validation import validate_id, validate_object_id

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


async def _update_step(task_id_str: str, step_idx: int, step_label: str, extra_updates: dict | None = None):
    try:
        async with session_scope() as session:
            result = await session.execute(select(ResearchTask).where(ResearchTask.id == task_id_str))
            t = result.scalars().first()
            if t:
                t.step_index = step_idx
                t.current_step = step_label
                if extra_updates:
                    if "sub_questions" in extra_updates:
                        t.sub_questions = extra_updates["sub_questions"]
                t.updated_at = datetime.now(timezone.utc)
    except Exception as err:
        logger.warning(f"Error updating step for research task {task_id_str}: {err}")


async def _execute_research_job(task_id_str: str, question: str, user_id: str, document_ids: list[str]):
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
        extra_db_updates = {}
        if node_output.get("sub_questions"):
            event["sub_questions"] = node_output["sub_questions"]
            extra_db_updates["sub_questions"] = node_output["sub_questions"]

        # Schedule broadcast on event loop
        asyncio.create_task(_broadcast_task_event(task_id_str, event))
        # Update DB async
        asyncio.create_task(_update_step(task_id_str, step_idx, step_label, extra_db_updates))

    try:
        res = await graph.run_research(
            question=question,
            user_id=user_id,
            document_ids=document_ids,
            on_step_callback=on_step_callback
        )
        now = datetime.now(timezone.utc)
        sub_questions_result = res.get("sub_questions", [])
        final_answer_text = res.get("executive_summary") or res.get("detailed_analysis", "")
        sources_list = res.get("sources", [])

        async with session_scope() as session:
            result = await session.execute(select(ResearchTask).where(ResearchTask.id == task_id_str))
            t = result.scalars().first()
            if t:
                t.status = "complete"
                t.step_index = 7
                t.current_step = "Research complete"
                t.result = res
                if sub_questions_result:
                    t.sub_questions = sub_questions_result
                t.final_answer = final_answer_text
                t.citations = sources_list
                t.updated_at = now

        await _broadcast_task_event(task_id_str, {
            "task_id": task_id_str,
            "status": "complete",
            "step_index": 7,
            "step_label": "Research complete",
            "result": res,
            "sub_questions": sub_questions_result,
            "timestamp": now.isoformat()
        })
    except Exception as e:
        logger.error(f"Research task {task_id_str} failed: {e}")
        now = datetime.now(timezone.utc)
        async with session_scope() as session:
            result = await session.execute(select(ResearchTask).where(ResearchTask.id == task_id_str))
            t = result.scalars().first()
            if t:
                t.status = "failed"
                t.error = str(e)
                t.error_message = str(e)
                t.updated_at = now

        await _broadcast_task_event(task_id_str, {
            "task_id": task_id_str,
            "status": "failed",
            "error": str(e),
            "timestamp": now.isoformat()
        })


async def start_research(user_id: str, question: str, document_ids: list[str], mode: str) -> dict:
    user_id_str = str(validate_id(user_id, "user ID"))

    valid_doc_ids = []
    if document_ids:
        async with session_scope() as session:
            for did in document_ids:
                clean_id = str(validate_id(did, "document ID", status_code=status.HTTP_400_BAD_REQUEST, error_detail=f"Invalid document ID format: {did}"))
                res = await session.execute(select(Document).where(Document.id == clean_id, Document.user_id == user_id_str))
                owned_doc = res.scalars().first()
                if not owned_doc:
                    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Document {did} not found")
                valid_doc_ids.append(clean_id)

    now = datetime.now(timezone.utc)
    async with session_scope() as session:
        task_obj = ResearchTask(
            user_id=user_id_str,
            question=question,
            document_ids=valid_doc_ids,
            mode=mode,
            status="running",
            step_index=0,
            current_step="Query received",
            created_at=now,
            updated_at=now
        )
        session.add(task_obj)
        await session.flush()
        task_dict = task_obj.to_dict()

    task_id_str = task_dict["id"]

    # Launch research job asynchronously so real progress events stream to client
    asyncio.create_task(_execute_research_job(
        task_id_str=task_id_str,
        question=question,
        user_id=user_id_str,
        document_ids=valid_doc_ids
    ))

    return task_dict


async def get_research_list(user_id: str) -> list:
    user_id_str = str(validate_id(user_id, "user ID"))
    async with session_scope() as session:
        result = await session.execute(
            select(ResearchTask).where(ResearchTask.user_id == user_id_str).order_by(ResearchTask.created_at.desc())
        )
        tasks = result.scalars().all()
        return [t.to_dict() for t in tasks]


async def get_research(research_id: str, user_id: str) -> dict:
    user_id_str = str(validate_id(user_id, "user ID"))
    task_id_str = str(validate_id(research_id, "research ID", status_code=status.HTTP_404_NOT_FOUND, error_detail="Research task not found"))
    async with session_scope() as session:
        result = await session.execute(select(ResearchTask).where(ResearchTask.id == task_id_str))
        task_obj = result.scalars().first()
        if not task_obj:
            raise HTTPException(status_code=404, detail="Research task not found")
        if str(task_obj.user_id) != user_id_str:
            raise HTTPException(status_code=403, detail="Forbidden")
        return task_obj.to_dict()
