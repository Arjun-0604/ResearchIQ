from pydantic import BaseModel, Field

class CompareRequest(BaseModel):
    document_ids: list[str] = Field(..., min_length=2)
