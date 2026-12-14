from pathlib import Path
from typing import Literal
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from brochure_generator import (
    build_source_pages,
    check_citations,
    compare_with_competitor,
    fact_check_brochure,
    format_comparison_markdown,
    generate_brochure,
)
from models import ClaimVerification, CompetitorComparison, SourcePage

app = FastAPI(title="Dossier Lens API")
BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
OUTPUT_DIR = BASE_DIR / "outputs"

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


class GenerateRequest(BaseModel):
    company_name: str = Field(..., min_length=1)
    url: str = Field(..., min_length=1)
    audience: Literal["general", "customer", "investor", "candidate"] = "general"
    tone: Literal["clear", "executive", "technical"] = "clear"
    save_files: bool = False


class CitationSummary(BaseModel):
    valid_ids: list[str]
    cited_ids: list[str]
    invalid_ids: list[str]
    unused_ids: list[str]


class GenerateResponse(BaseModel):
    brochure_md: str
    citations: CitationSummary
    claims: list[ClaimVerification]
    sources: list[SourcePage]


class CompareRequest(BaseModel):
    primary_name: str = Field(..., min_length=1)
    primary_url: str = Field(..., min_length=1)
    competitor_name: str = Field(..., min_length=1)
    competitor_url: str = Field(..., min_length=1)
    save_file: bool = False


class CompareResponse(BaseModel):
    comparison: CompetitorComparison
    comparison_md: str


def normalize_url(raw_url: str) -> str:
    cleaned = raw_url.strip()
    if not cleaned.startswith(("http://", "https://")):
        return f"https://{cleaned}"
    return cleaned


def to_slug(text: str, fallback: str = "company") -> str:
    slug = "".join(ch.lower() if ch.isalnum() else "_" for ch in text).strip("_")
    return slug or fallback


@app.get("/")
def serve_home() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.post("/api/generate", response_model=GenerateResponse)
def generate_endpoint(payload: GenerateRequest) -> GenerateResponse:
    url = normalize_url(payload.url)
    slug = to_slug(payload.company_name, "company")

    md_path = OUTPUT_DIR / f"{slug}_{payload.audience}.md" if payload.save_files else None
    html_path = OUTPUT_DIR / f"{slug}_{payload.audience}.html" if payload.save_files else None

    try:
        brochure_md, pages = generate_brochure(
            company_name=payload.company_name.strip(),
            url=url,
            audience=payload.audience,
            tone=payload.tone,
            output_md=md_path,
            output_html=html_path,
        )
        citation_data = check_citations(brochure_md, pages)
        report = fact_check_brochure(brochure_md, pages)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Generation failed: {exc}") from exc

    return GenerateResponse(
        brochure_md=brochure_md,
        citations=CitationSummary(**citation_data),
        claims=report.claims,
        sources=pages,
    )


@app.post("/api/compare", response_model=CompareResponse)
def compare_endpoint(payload: CompareRequest) -> CompareResponse:
    primary_url = normalize_url(payload.primary_url)
    competitor_url = normalize_url(payload.competitor_url)

    try:
        primary_pages = build_source_pages(primary_url, max_subpages=5, prefix="S")
        comparison = compare_with_competitor(
            primary_name=payload.primary_name.strip(),
            primary_pages=primary_pages,
            competitor_name=payload.competitor_name.strip(),
            competitor_url=competitor_url,
        )
        comp_md = format_comparison_markdown(comparison)
        if payload.save_file:
            OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
            out_file = (
                OUTPUT_DIR
                / f"{to_slug(payload.primary_name)}_vs_{to_slug(payload.competitor_name, 'competitor')}_comparison.md"
            )
            out_file.write_text(comp_md, encoding="utf-8")
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Comparison failed: {exc}") from exc

    return CompareResponse(comparison=comparison, comparison_md=comp_md)