from pydantic import BaseModel
from typing import Optional

class ChatRequest(BaseModel):
    message: str
    conversation_id: Optional[str] = None
    document_ids: Optional[list[str]] = None

class RenameConversationRequest(BaseModel):
    title: str
