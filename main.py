from pathlib import Path
from brochure_generator import (
    check_citations,
    compare_with_competitor,
    fact_check_brochure,
    format_comparison_markdown,
    generate_brochure,
)

VALID_AUDIENCES = {"general", "customer", "investor", "candidate"}
VALID_TONES = {"clear", "executive", "technical"}
OUTPUT_DIR = Path("outputs")


def normalize_url(raw_url: str) -> str:
    cleaned = raw_url.strip()
    if cleaned and not cleaned.startswith(("http://", "https://")):
        return f"https://{cleaned}"
    return cleaned


def to_slug(text: str, fallback: str = "company") -> str:
    slug = "".join(ch.lower() if ch.isalnum() else "_" for ch in text).strip("_")
    return slug or fallback


def main() -> None:
    company_name = input("Company name: ").strip()
    url = normalize_url(input("Company website URL: "))

    if not company_name or not url:
        print("Both company name and URL are required.")
        return

    raw_audience = (
        input("Audience (general / customer / investor / candidate) [general]: ")
        .strip()
        .lower()
    )
    audience = raw_audience if raw_audience in VALID_AUDIENCES else "general"

    raw_tone = (
        input("Tone (clear / executive / technical) [clear]: ")
        .strip()
        .lower()
    )
    tone = raw_tone if raw_tone in VALID_TONES else "clear"

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    slug = to_slug(company_name, "company")

    brochure_md, pages = generate_brochure(
        company_name=company_name,
        url=url,
        audience=audience,
        tone=tone,
        output_md=OUTPUT_DIR / f"{slug}_{audience}.md",
        output_html=OUTPUT_DIR / f"{slug}_{audience}.html",
    )

    citation_check = check_citations(brochure_md, pages)
    print("\n--- Citation Check ---")
    print("Available source IDs:", ", ".join(citation_check["valid_ids"]))
    print("Invalid source IDs:", citation_check["invalid_ids"] or "None")

    report = fact_check_brochure(brochure_md, pages)
    print("\n--- Fact Check Report ---")
    for item in report.claims:
        src_label = ", ".join(item.source_ids) if item.source_ids else "No source tag"
        print(f"[{item.status}] ({src_label}) {item.claim}")
        print(f"   Note: {item.note}")

    wants_comparison = (
        input("\nCompare against a competitor? (y/n) [n]: ").strip().lower() == "y"
    )
    if wants_comparison:
        comp_name = input("Competitor company name: ").strip()
        comp_url = normalize_url(input("Competitor website URL: "))
        if comp_name and comp_url:
            comparison = compare_with_competitor(
                primary_name=company_name,
                primary_pages=pages,
                competitor_name=comp_name,
                competitor_url=comp_url,
            )
            comp_md = format_comparison_markdown(comparison)
            print(f"\n--- Competitor Comparison: {comparison.primary_company} vs. {comparison.competitor_company} ---")
            print(comp_md)

            comp_file = OUTPUT_DIR / f"{slug}_vs_{to_slug(comp_name, 'competitor')}_comparison.md"
            comp_file.write_text(comp_md, encoding="utf-8")
            print(f"Saved comparison report -> {comp_file}")


if __name__ == "__main__":
    main()