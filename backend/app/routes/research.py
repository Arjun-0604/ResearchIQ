from fastapi import APIRouter, Depends
from app.utils.dependencies import get_current_user
from app.schemas.research import ResearchRequest
from app.services import research_service

router = APIRouter(prefix="/api/research", tags=["research"])

@router.post("/")
async def start_research(request: ResearchRequest, user: dict = Depends(get_current_user)):
    return await research_service.start_research(
        str(user["_id"]),
        request.question,
        request.document_ids,
        request.mode
    )

@router.get("/")
async def get_research_list(user: dict = Depends(get_current_user)):
    return await research_service.get_research_list(str(user["_id"]))

@router.get("/{research_id}")
async def get_research(research_id: str, user: dict = Depends(get_current_user)):
    return await research_service.get_research(research_id, str(user["_id"]))
