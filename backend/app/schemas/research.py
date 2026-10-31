from pydantic import BaseModel, Field

class ResearchRequest(BaseModel):
    question: str
    document_ids: list[str] = Field(default_factory=list)
    mode: str = Field(default="documents", pattern="^(documents|deep)$")
