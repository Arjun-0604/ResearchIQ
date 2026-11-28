from typing import Optional, Any
from pydantic import BaseModel, Field


class CompareRequest(BaseModel):
    document_ids: list[str] = Field(..., min_length=2, max_length=5)


class DocumentMetadataInfo(BaseModel):
    id: str
    filename: str
    page_count: int = 0
    summary: Optional[Any] = None


class ClaimCitation(BaseModel):
    document_id: str
    document_name: str
    page: int = 1
    chunk_id: str
    evidence_excerpt: str
    passage_text: Optional[str] = None
    anchor_phrase: Optional[str] = None
    char_offset: Optional[dict[str, int]] = None
    confidence: float = 1.0
    status: str = "supported"


class StructuredClaim(BaseModel):
    text: str
    verification_status: str = "supported"  # supported, partially_supported, unsupported, unverified
    claim_type: str = "comparative_analysis"  # reported_result, comparative_analysis
    numerical_status: str = "not_applicable"  # verified, unverified, not_applicable
    citations: list[ClaimCitation] = Field(default_factory=list)
    explanation: Optional[str] = None


class ComparisonVerificationSummary(BaseModel):
    total_claims: int = 0
    supported_claims: int = 0
    partially_supported_claims: int = 0
    unsupported_claims: int = 0
    unverified_claims: int = 0
    grounding_score: Optional[float] = None


class ComparisonResponse(BaseModel):
    overview: str = ""
    research_problem: str = ""
    methodology_comparison: str = ""
    approach: str = ""
    datasets: str = ""
    results_comparison: str = ""
    similarities: list[str] = Field(default_factory=list)
    differences: list[str] = Field(default_factory=list)
    contradictions_or_conflicts: list[str] = Field(default_factory=list)
    key_takeaways: str = ""
    documents: list[DocumentMetadataInfo] = Field(default_factory=list)
    comparison_id: Optional[str] = None
    created_at: Optional[str] = None
    structured_similarities: list[StructuredClaim] = Field(default_factory=list)
    structured_differences: list[StructuredClaim] = Field(default_factory=list)
    structured_contradictions: list[StructuredClaim] = Field(default_factory=list)
    claims: list[StructuredClaim] = Field(default_factory=list)
    verification: Optional[ComparisonVerificationSummary] = None
