from bs4 import BeautifulSoup
import requests

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
}
TIMEOUT = (4.0, 12.0)


def fetch_page(url: str, max_chars: int = 2500) -> tuple[str, str]:
    """Return (title, visible_text) for a URL."""
    response = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
    response.raise_for_status()

    soup = BeautifulSoup(response.content, "html.parser")
    title = (
        soup.title.string.strip()
        if soup.title and soup.title.string
        else "Untitled Page"
    )

    if soup.body:
        for tag in soup.body(["script", "style", "img", "input", "noscript", "svg"]):
            tag.decompose()
        text = soup.body.get_text(separator="\n", strip=True)
    else:
        text = ""

    return title, text[:max_chars]


def fetch_page_links(url: str) -> list[str]:
    """Return non-empty href links from a page."""
    response = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
    response.raise_for_status()

    soup = BeautifulSoup(response.content, "html.parser")
    raw_links = [anchor.get("href") for anchor in soup.find_all("a")]
    return [link.strip() for link in raw_links if link and link.strip()]