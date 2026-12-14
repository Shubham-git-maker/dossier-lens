from typing import Literal
from pydantic import BaseModel, Field


class SelectedLink(BaseModel):
    link_type: str = Field(description="Category such as about, product, pricing, or careers")
    url: str = Field(description="URL found on the page")


class LinkSelectionResult(BaseModel):
    links: list[SelectedLink] = Field(default_factory=list)


class SourcePage(BaseModel):
    source_id: str
    url: str
    title: str
    content: str


class ClaimVerification(BaseModel):
    claim: str = Field(description="Specific factual statement from the brochure")
    status: Literal["SUPPORTED", "PARTIAL", "UNSUPPORTED"] = Field(
        description="Whether the scraped sources support the claim"
    )
    source_ids: list[str] = Field(
        default_factory=list,
        description="Source IDs like S1 or S2 that back this claim",
    )
    note: str = Field(description="Brief explanation grounded in the source text")


class FactCheckReport(BaseModel):
    claims: list[ClaimVerification] = Field(default_factory=list)


class DimensionComparison(BaseModel):
    dimension: str = Field(description="Aspect compared, such as Core Offerings or Target Audience")
    primary_summary: str = Field(description="Grounded summary for the main company")
    competitor_summary: str = Field(description="Grounded summary for the competitor")
    key_difference: str = Field(description="Concise contrast grounded in provided sources")


class CompetitorComparison(BaseModel):
    primary_company: str
    competitor_company: str
    dimensions: list[DimensionComparison] = Field(default_factory=list)