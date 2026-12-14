# Dossier Lens

Dossier Lens is a Python and FastAPI web application that scrapes company web pages, generates grounded company brochures tailored by audience and tone, verifies source citations and factual claims, and supports opt-in competitor comparisons.

## Key Features

- **Multi-Page Web Grounding:** Fetches landing pages and selects relevant subpages (`scraper.py`, `link_selector.py`) to build numbered source blocks.
- **Audience & Tone Control:** Generates structured brochures tailored to `general`, `customer`, `investor`, or `candidate` audiences with `clear`, `executive`, or `technical` tone.
- **Citation & Fact Verification:** Checks source IDs and evaluates generated claims (`models.py`, `brochure_generator.py`), surfaced in a collapsible report in the UI.
- **Opt-In Competitor Comparison:** Compares a primary company against a competitor across core dimensions when requested.
- **FastAPI + Browser UI:** Serves a lightweight web interface (`api.py`, `static/index.html`) backed by Pydantic request/response models.

## Project Structure

- `api.py` — FastAPI routes (`/`, `/api/generate`, `/api/compare`) and Pydantic schemas.
- `brochure_generator.py` — Source assembly, brochure generation, citation checks, fact-checking, and competitor comparison.
- `link_selector.py` — Selects relevant internal links to scrape alongside the landing page.
- `scraper.py` — Fetches and extracts text from web pages.
- `models.py` — Pydantic data models for sources, claims, and comparisons.
- `static/index.html` — Browser UI for generating brochures, viewing comparisons, and expanding verification details.
- `main.py` — CLI entry point that writes optional outputs to `outputs/`.

## Setup & Local Run

1. Install dependencies using `uv`:
   ```bash
   uv sync

   