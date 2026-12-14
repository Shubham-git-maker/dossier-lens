import html as html_lib
import os
from pathlib import Path
import re
from urllib.parse import urljoin
from dotenv import load_dotenv
from openai import OpenAI
from link_selector import select_relevant_links
from models import CompetitorComparison, FactCheckReport, SourcePage
from scraper import fetch_page

load_dotenv(override=True)
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

MODEL = "gpt-4o-mini"

AUDIENCE_SECTIONS = {
    "general": """
Create a structured company brochure with these sections:
1. **Overview** — What the company does and who it serves.
2. **What We Offer** — Products, services, or capabilities supported by the sources.
3. **Key Highlights** — Notable facts, mission, or company details supported by the sources.
""",
    "customer": """
Create a customer-focused brochure with these sections:
1. **Why It Matters** — Problems addressed and practical value supported by the sources.
2. **Core Offerings** — Main products, features, or tools supported by the sources.
3. **Who It's For** — Customer segments or use cases supported by the sources.
""",
    "investor": """
Create an investor-focused brochure with these sections:
1. **Business & Value Model** — How the company operates based on the sources.
2. **Product & Market Footprint** — Offerings, scale signals, or milestones supported by the sources.
3. **Key Facts & Context** — Additional concrete details from the sources.
""",
    "candidate": """
Create a candidate-focused company brochure with these sections:
1. **Who We Are & Mission** — What the company does and its direction based on the sources.
2. **Products & Focus Areas** — What the team builds and emphasizes in the sources.
3. **Culture & Team Environment** — Values, work style, or team details mentioned in the sources.
""",
}

TONE_STYLES = {
    "clear": "Use clear, direct, approachable language without buzzwords.",
    "executive": "Write concisely for busy leaders and decision-makers.",
    "technical": "Highlight technical capabilities, integrations, or architecture when present in the sources.",
}

BROCHURE_SYSTEM_PROMPT = """
You write grounded company brochures strictly from numbered source blocks ([S1], [S2], ...).
Rules:
- Output clean Markdown directly (do not wrap the entire output in ```markdown).
- Use clear section headings (##) and concise bullet points or short paragraphs; avoid deep nested # clutter or raw symbols.
- If the user's entered company name has a typo relative to the official brand name shown in the scraped sources/URL, use the official company name from the sources consistently throughout the brochure.
- Do not invent facts, metrics, or claims missing from the sources; state when details are not found in the provided pages.
- Check spacing between words so no words run together.
- Keep prose clean and natural; list cited sources cleanly at the end under "## Sources" linking each source to its URL.
"""

FACT_CHECK_SYSTEM_PROMPT = """
You verify factual claims in a generated company brochure against the provided source pages.
Rules:
- Mark a claim SUPPORTED only if clearly backed by the source text.
- Mark a claim PARTIAL if loosely implied or only partly supported by the source text.
- Mark a claim UNSUPPORTED if not found in or contradicted by the source text.
- Keep notes concise, accurate, and properly spaced.
"""

COMPARE_SYSTEM_PROMPT = """
You compare two companies strictly using the provided source pages for each company.
Rules:
- Use each company's real brand name from its sources if the entered name had a typo.
- Do not invent facts or assume details absent from a company's sources; state clearly when a detail is not mentioned on a site.
- Compare dimensions such as Positioning, Core Offerings, Target Audience, and Notable Highlights.
- Keep each summary concise and grounded.
"""


def build_source_pages(url: str, max_subpages: int = 5, prefix: str = "S") -> list[SourcePage]:
    pages: list[SourcePage] = []
    seen_urls: set[str] = set()

    landing_title, landing_text = fetch_page(url, max_chars=2500)
    seen_urls.add(url)
    pages.append(
        SourcePage(
            source_id=f"{prefix}1",
            url=url,
            title=landing_title,
            content=landing_text,
        )
    )

    selection = select_relevant_links(url)
    for item in selection.links:
        if len(pages) > max_subpages:
            break
        resolved_url = urljoin(url, item.url)
        if not resolved_url.startswith(("http://", "https://")) or resolved_url in seen_urls:
            continue
        seen_urls.add(resolved_url)

        try:
            page_title, page_text = fetch_page(resolved_url, max_chars=2000)
            if not page_text.strip():
                continue
            next_id = f"{prefix}{len(pages) + 1}"
            pages.append(
                SourcePage(
                    source_id=next_id,
                    url=resolved_url,
                    title=page_title or item.link_type,
                    content=page_text,
                )
            )
        except Exception:
            continue

    return pages


def format_sources_for_prompt(pages: list[SourcePage]) -> str:
    blocks = []
    for page in pages:
        blocks.append(
            f"[{page.source_id}] URL: {page.url}\n"
            f"Title: {page.title}\n"
            f"Content:\n{page.content}"
        )
    return "\n\n---\n\n".join(blocks)


def check_citations(brochure_md: str, pages: list[SourcePage]) -> dict:
    valid_ids = {page.source_id for page in pages}
    found_tags = re.findall(r"\bS\d+\b", brochure_md)
    cited_ids = set(found_tags)
    invalid_ids = sorted(cited_ids - valid_ids)
    unused_ids = sorted(valid_ids - cited_ids)
    return {
        "valid_ids": sorted(valid_ids),
        "cited_ids": sorted(cited_ids),
        "invalid_ids": invalid_ids,
        "unused_ids": unused_ids,
    }


def fact_check_brochure(
    brochure_md: str,
    pages: list[SourcePage],
    model: str = MODEL,
) -> FactCheckReport:
    formatted_sources = format_sources_for_prompt(pages)
    user_prompt = (
        f"Brochure:\n{brochure_md}\n\n"
        f"Source Pages:\n{formatted_sources}"
    )

    completion = client.beta.chat.completions.parse(
        model=model,
        messages=[
            {"role": "system", "content": FACT_CHECK_SYSTEM_PROMPT.strip()},
            {"role": "user", "content": user_prompt},
        ],
        response_format=FactCheckReport,
    )
    parsed = completion.choices[0].message.parsed
    return parsed if parsed else FactCheckReport(claims=[])


def compare_with_competitor(
    primary_name: str,
    primary_pages: list[SourcePage],
    competitor_name: str,
    competitor_url: str,
    model: str = MODEL,
) -> CompetitorComparison:
    competitor_pages = build_source_pages(competitor_url, max_subpages=4, prefix="C")
    primary_block = format_sources_for_prompt(primary_pages)
    competitor_block = format_sources_for_prompt(competitor_pages)

    user_prompt = (
        f"Primary Company Input: {primary_name}\n"
        f"Primary Sources:\n{primary_block}\n\n"
        f"Competitor Company Input: {competitor_name}\n"
        f"Competitor Sources:\n{competitor_block}"
    )

    completion = client.beta.chat.completions.parse(
        model=model,
        messages=[
            {"role": "system", "content": COMPARE_SYSTEM_PROMPT.strip()},
            {"role": "user", "content": user_prompt},
        ],
        response_format=CompetitorComparison,
    )
    parsed = completion.choices[0].message.parsed
    if parsed:
        return parsed
    return CompetitorComparison(
        primary_company=primary_name,
        competitor_company=competitor_name,
        dimensions=[],
    )


def format_comparison_markdown(comparison: CompetitorComparison) -> str:
    lines = [
        f"# Competitor Comparison: {comparison.primary_company} vs. {comparison.competitor_company}",
        "",
    ]
    for dim in comparison.dimensions:
        lines.extend([
            f"## {dim.dimension}",
            f"- **{comparison.primary_company}:** {dim.primary_summary}",
            f"- **{comparison.competitor_company}:** {dim.competitor_summary}",
            f"- **Key Difference:** {dim.key_difference}",
            "",
        ])
    return "\n".join(lines).strip() + "\n"


def markdown_to_html(md_text: str, page_title: str) -> str:
    escaped_title = html_lib.escape(page_title)
    lines = md_text.splitlines()
    html_lines: list[str] = []
    in_list = False

    for line in lines:
        stripped = line.strip()
        if not stripped:
            if in_list:
                html_lines.append("</ul>")
                in_list = False
            continue

        if stripped.startswith("### "):
            if in_list:
                html_lines.append("</ul>")
                in_list = False
            html_lines.append(f"<h3>{html_lib.escape(stripped[4:])}</h3>")
        elif stripped.startswith("## "):
            if in_list:
                html_lines.append("</ul>")
                in_list = False
            html_lines.append(f"<h2>{html_lib.escape(stripped[3:])}</h2>")
        elif stripped.startswith("# "):
            if in_list:
                html_lines.append("</ul>")
                in_list = False
            html_lines.append(f"<h1>{html_lib.escape(stripped[2:])}</h1>")
        elif stripped.startswith(("- ", "* ")):
            if not in_list:
                html_lines.append("<ul>")
                in_list = True
            item_html = re.sub(
                r"\*\*(.+?)\*\*",
                r"<strong>\1</strong>",
                html_lib.escape(stripped[2:]),
            )
            html_lines.append(f"<li>{item_html}</li>")
        else:
            if in_list:
                html_lines.append("</ul>")
                in_list = False
            para_html = re.sub(
                r"\*\*(.+?)\*\*",
                r"<strong>\1</strong>",
                html_lib.escape(stripped),
            )
            html_lines.append(f"<p>{para_html}</p>")

    if in_list:
        html_lines.append("</ul>")

    body_html = "\n".join(html_lines)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{escaped_title}</title>
  <style>
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      max-width: 800px;
      margin: 40px auto;
      padding: 0 24px;
      line-height: 1.65;
      color: #1f2937;
      background: #ffffff;
    }}
    h1 {{ font-size: 2rem; border-bottom: 2px solid #e5e7eb; padding-bottom: 10px; }}
    h2 {{ font-size: 1.35rem; color: #111827; margin-top: 28px; }}
    h3 {{ font-size: 1.1rem; color: #374151; margin-top: 20px; }}
    ul {{ padding-left: 22px; }}
    li {{ margin-bottom: 8px; }}
  </style>
</head>
<body>
{body_html}
</body>
</html>
"""


def generate_brochure(
    company_name: str,
    url: str,
    audience: str = "general",
    tone: str = "clear",
    output_md: str | Path | None = None,
    output_html: str | Path | None = None,
    model: str = MODEL,
) -> tuple[str, list[SourcePage]]:
    sections = AUDIENCE_SECTIONS.get(audience, AUDIENCE_SECTIONS["general"]).strip()
    tone_instruction = TONE_STYLES.get(tone, TONE_STYLES["clear"]).strip()
    pages = build_source_pages(url)
    formatted_sources = format_sources_for_prompt(pages)

    user_prompt = (
        f"Company Name Input (correct if misspelled vs. source pages): {company_name}\n"
        f"Target Audience: {audience}\n"
        f"Style: {tone_instruction}\n"
        f"{sections}\n\n"
        f"Numbered Sources:\n{formatted_sources}"
    )

    stream = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": BROCHURE_SYSTEM_PROMPT.strip()},
            {"role": "user", "content": user_prompt},
        ],
        stream=True,
    )

    chunks: list[str] = []
    for chunk in stream:
        delta = chunk.choices[0].delta.content or ""
        print(delta, end="", flush=True)
        chunks.append(delta)
    print()

    brochure_md = "".join(chunks)

    if output_md:
        md_path = Path(output_md)
        md_path.parent.mkdir(parents=True, exist_ok=True)
        md_path.write_text(brochure_md, encoding="utf-8")
        print(f"Saved Markdown brochure -> {md_path}")

    if output_html:
        html_path = Path(output_html)
        html_path.parent.mkdir(parents=True, exist_ok=True)
        brochure_html = markdown_to_html(brochure_md, f"{company_name} Brochure")
        html_path.write_text(brochure_html, encoding="utf-8")
        print(f"Saved HTML brochure -> {html_path}")

    return brochure_md, pages