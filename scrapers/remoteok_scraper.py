import re
from typing import Any, Dict, List
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup
from config import Config


def _clean_html(raw_html: str) -> str:
    if not isinstance(raw_html, str) or not raw_html:
        return ""
    soup = BeautifulSoup(raw_html, "html.parser")
    return re.sub(r"\s+", " ", soup.get_text(" ", strip=True))


def scrape_remoteok() -> List[Dict[str, Any]]:
    """Fetch recent jobs from RemoteOK public JSON API."""
    url = "https://remoteok.com/api"
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AutonomousJobAgent/1.0"}
    jobs: List[Dict[str, Any]] = []

    try:
        resp = requests.get(url, headers=headers, timeout=20)
        resp.raise_for_status()
        data = resp.json()

        listings = data if isinstance(data, list) else []
        keywords = [k.lower() for k in Config.SEARCH_KEYWORDS]

        for item in listings:
            if not isinstance(item, dict):
                continue
            title = str(item.get("position") or "").strip()
            company = str(item.get("company") or "").strip()
            href = item.get("url")
            if not title or not isinstance(href, str) or not href.strip():
                continue
            job_url = urljoin(url, href.strip())

            tags = item.get("tags")
            tags = " ".join(tag for tag in tags if isinstance(tag, str)).lower() if isinstance(tags, list) else ""
            desc = _clean_html(item.get("description", ""))
            searchable_text = f"{title.lower()} {tags} {desc[:500].lower()}"

            # Light pre-filter using configured search keywords
            if keywords and not any(kw in searchable_text for kw in keywords):
                continue

            jobs.append(
                {
                    "job_url": job_url,
                    "job_title": title,
                    "company": company or "Unknown Company",
                    "location": str(item.get("location") or "Remote").strip(),
                    "portal": "remoteok",
                    "job_description": desc[:3000],
                    "apply_type": "email",  # RemoteOK external links route cleanly to HR outreach
                }
            )
    except Exception as exc:
        print(f"[Scraper:RemoteOK] Error fetching listings: {exc}")

    return jobs[:30]


if __name__ == "__main__":
    results = scrape_remoteok()
    print(f"RemoteOK fetched: {len(results)} jobs")
    if results:
        print("Sample:", results[0]["job_title"], "@", results[0]["company"])
