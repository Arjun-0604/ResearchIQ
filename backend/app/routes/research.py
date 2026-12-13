import json
import asyncio
from fastapi import APIRouter, Depends, HTTPException, Query
from starlette.responses import StreamingResponse, Response
from app.utils.dependencies import get_current_user
from app.schemas.research import ResearchRequest
from app.services import research_service
from app.services.auth_service import get_user_llm_preferences
from app.services.export_service import (
    export_research_to_pdf,
    export_research_to_docx,
    export_research_to_markdown,
)

router = APIRouter(prefix="/api/research", tags=["research"])



@router.post("/")
async def start_research(request: ResearchRequest, user: dict = Depends(get_current_user)):
    user_id = str(user.get("id") or user.get("_id"))
    user_prefs = await get_user_llm_preferences(user_id)
    return await research_service.start_research(
        user_id=user_id,
        question=request.question,
        document_ids=request.document_ids,
        mode=request.mode,
        model=user_prefs["model"],
        temperature=user_prefs["temperature"],
    )


@router.get("/")
async def get_research_list(user: dict = Depends(get_current_user)):
    user_id = str(user.get("id") or user.get("_id"))
    return await research_service.get_research_list(user_id)


@router.get("/{research_id}")
async def get_research(research_id: str, user: dict = Depends(get_current_user)):
    user_id = str(user.get("id") or user.get("_id"))
    return await research_service.get_research(research_id, user_id)


@router.post("/{research_id}/cancel")
async def cancel_research(research_id: str, user: dict = Depends(get_current_user)):
    """
    Explicitly cancels an active background research task (Audit Finding F-05).
    Releases handles and updates task status to 'cancelled'.
    """
    user_id = str(user.get("id") or user.get("_id"))
    return await research_service.cancel_research_task(research_id, user_id)


@router.get("/{research_id}/events")
async def get_research_events(research_id: str, user: dict = Depends(get_current_user)):
    """
    Server-Sent Events (SSE) streaming endpoint delivering real-time task progress steps and completion.
    """
    user_id = str(user.get("id") or user.get("_id"))
    task = await research_service.get_research(research_id, user_id)

    async def event_generator():
        # First send the current persisted state
        initial_event = {
            "task_id": research_id,
            "status": task.get("status", "running"),
            "step_index": task.get("step_index", 0),
            "step_label": task.get("current_step", "Processing"),
            "result": task.get("result"),
            "error": task.get("error")
        }
        yield f"event: progress\ndata: {json.dumps(initial_event)}\n\n"

        if task.get("status") in ("complete", "failed", "cancelled"):
            yield f"event: done\ndata: {json.dumps({'status': task.get('status')})}\n\n"
            return

        queue = research_service.register_task_listener(research_id)
        try:
            while True:
                try:
                    event_data = await asyncio.wait_for(queue.get(), timeout=30.0)
                    yield f"event: progress\ndata: {json.dumps(event_data)}\n\n"
                    if event_data.get("status") in ("complete", "failed", "cancelled"):
                        yield f"event: done\ndata: {json.dumps({'status': event_data.get('status')})}\n\n"
                        break
                except asyncio.TimeoutError:
                    # Keep-alive heartbeat
                    yield ": ping\n\n"
        finally:
            research_service.unregister_task_listener(research_id, queue)

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.get("/{research_id}/export")
async def export_research(
    research_id: str,
    format: str = Query("pdf", pattern="^(pdf|docx|md|markdown)$"),
    user: dict = Depends(get_current_user)
):
    """
    Exports a completed research dossier into PDF, DOCX, or Markdown format.
    """
    user_id = str(user.get("id") or user.get("_id"))
    task = await research_service.get_research(research_id, user_id)

    if not task:
        raise HTTPException(status_code=404, detail="Research task not found")

    fmt = format.lower()
    clean_title = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in task.get("question", "report")[:30])

    if fmt == "pdf":
        pdf_bytes = export_research_to_pdf(task)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="Research_Report_{clean_title}.pdf"'}
        )
    elif fmt == "docx":
        docx_bytes = export_research_to_docx(task)
        return Response(
            content=docx_bytes,
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            headers={"Content-Disposition": f'attachment; filename="Research_Report_{clean_title}.docx"'}
        )
    else:  # md / markdown
        md_text = export_research_to_markdown(task)
        return Response(
            content=md_text.encode("utf-8"),
            media_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="Research_Report_{clean_title}.md"'}
        )

