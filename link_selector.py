import os
from dotenv import load_dotenv
from openai import OpenAI
from models import LinkSelectionResult
from scraper import fetch_page_links

load_dotenv(override=True)
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

MODEL = "gpt-4o-mini"

LINK_SYSTEM_PROMPT = """
You select website links relevant to building a factual company brochure
(such as About, Company, Products, Solutions, Pricing, or Careers).
Exclude privacy/legal pages, login/signup pages, social share links, and mailto/tel links.
"""


def select_relevant_links(url: str, model: str = MODEL) -> LinkSelectionResult:
    links = fetch_page_links(url)
    formatted_links = "\n".join(links[:80])

    user_prompt = (
        f"Base URL: {url}\n"
        "Select the most relevant brochure links.\n\n"
        f"Links:\n{formatted_links}"
    )

    completion = client.beta.chat.completions.parse(
        model=model,
        messages=[
            {"role": "system", "content": LINK_SYSTEM_PROMPT.strip()},
            {"role": "user", "content": user_prompt},
        ],
        response_format=LinkSelectionResult,
    )
    parsed = completion.choices[0].message.parsed
    return parsed if parsed else LinkSelectionResult(links=[])