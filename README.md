# Brochure Generator Lab

A step-by-step project that scrapes a company website, uses an LLM to pick relevant pages, and generates a tailored brochure.

## Setup
1. Create and activate a Python virtual environment.
2. Install dependencies (`requests`, `beautifulsoup4`, `python-dotenv`, `openai`).
3. Create a `.env` file in this folder with your API key:
   ```env
   OPENAI_API_KEY=your_api_key_here