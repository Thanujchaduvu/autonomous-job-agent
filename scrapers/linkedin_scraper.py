import datetime
import random
import time
from urllib.parse import quote_plus
import requests
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright
from config import Config

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

DAILY_QUERY_POOL = [
    "AI Engineer",
    "Generative AI Engineer",
    "Machine Learning Engineer",
    "Full Stack Developer",
    "Python Developer FastAPI",
    "Next.js React Developer",
    "LLM RAG Engineer",
    "Software Development Engineer",
    "AI Agent Developer",
]


def _get_todays_queries() -> list[str]:
    base = list(getattr(Config, "SEARCH_QUERIES", None) or [])
    pool = list(dict.fromkeys(base + DAILY_QUERY_POOL))
    day_offset = datetime.date.today().toordinal() % len(pool)
    rotated = pool[day_offset:] + pool[:day_offset]
    return rotated[:3]


def _parse_guest_cards(html: str, location: str = "India") -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    jobs = []
    for card in soup.select("li"):
        title_el = card.select_one("h3.base-search-card__title")
        company_el = card.select_one("h4.base-search-card__subtitle")
        loc_el = card.select_one("span.job-search-card__location")
        link_el = card.select_one("a.base-card__full-link")
        if not (title_el and link_el):
            continue
        url = link_el.get("href", "").split("?")[0].strip()
        title = title_el.get_text(" ", strip=True)
        if not url or not title:
            continue
        jobs.append({
            "job_title": title,
            "company": company_el.get_text(strip=True) if company_el else "Unknown",
            "location": loc_el.get_text(strip=True) if loc_el else location,
            "job_url": url,
            "portal": "linkedin",
            "job_description": "",
            "apply_type": "email",
        })
    return jobs


def _scrape_authenticated_playwright(queries: list[str], location: str) -> list[dict]:
    jobs = []
    seen = set()
    try:
        with sync_playwright() as p:
            ctx = p.chromium.launch_persistent_context(
                user_data_dir="data/linkedin_profile",
                headless=True,
                viewport={"width": 1366, "height": 768},
                args=["--disable-blink-features=AutomationControlled"],
            )
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            for q in queries:
                search_url = (
                    f"https://www.linkedin.com/jobs/search/?keywords={quote_plus(q)}"
                    f"&location={quote_plus(location)}&f_TPR=r86400&sortBy=DD"
                )
                try:
                    page.goto(search_url, wait_until="domcontentloaded", timeout=25000)
                    page.wait_for_timeout(4000)
                    if "login" in page.url or "authwall" in page.url:
                        print("[Scraper:LinkedIn:Playwright] Not logged in. Run the linkedin_profile login helper once.")
                        break
                    for _ in range(3):
                        page.mouse.wheel(0, 1200)
                        page.wait_for_timeout(1000)
                    cards = page.query_selector_all("[data-job-id]")
                    for card in cards[:15]:
                        job_id = card.get_attribute("data-job-id")
                        link = card.query_selector("a[href*='/jobs/view/']")
                        company_el = card.query_selector(
                            ".artdeco-entity-lockup__subtitle, span.job-card-container__primary-description"
                        )
                        loc_el = card.query_selector(
                            ".artdeco-entity-lockup__caption, li.job-card-container__metadata-item"
                        )
                        if not (job_id and link):
                            continue
                        full_url = f"https://www.linkedin.com/jobs/view/{job_id}/"
                        if full_url in seen:
                            continue
                        raw_title = link.inner_text().strip().split("\n")[0]
                        if not raw_title:
                            continue
                        jobs.append({
                            "job_title": raw_title,
                            "company": company_el.inner_text().strip() if company_el else "Unknown",
                            "location": loc_el.inner_text().strip() if loc_el else location,
                            "job_url": full_url,
                            "portal": "linkedin",
                            "job_description": "",
                            "apply_type": "email",
                        })
                        seen.add(full_url)
                except Exception as exc:
                    print(f"[Scraper:LinkedIn:Playwright] Warning for '{q}': {exc}")
            ctx.close()
    except Exception as exc:
        print(f"[Scraper:LinkedIn:Playwright] Browser context error: {exc}")
    return jobs


def scrape_linkedin() -> list[dict]:
    queries = _get_todays_queries()
    location = getattr(Config, "TARGET_LOCATION", None) or next(iter(Config.SEARCH_LOCATION), "India")
    collected = []
    seen_urls = set()

    # Try the authenticated profile before public search.
    for item in _scrape_authenticated_playwright(queries, location):
        if item["job_url"] not in seen_urls:
            seen_urls.add(item["job_url"])
            collected.append(item)

    if collected:
        return collected

    # Use the guest API before trying the public search page.
    for q in queries:
        for endpoint in (
            f"https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search?keywords={quote_plus(q)}&location={quote_plus(location)}&f_TPR=r86400&sortBy=DD&start=0",
            f"https://www.linkedin.com/jobs/search?keywords={quote_plus(q)}&location={quote_plus(location)}&f_TPR=r86400&sortBy=DD",
        ):
            try:
                resp = requests.get(endpoint, headers=HEADERS, timeout=15)
                if resp.status_code == 429:
                    print("[Scraper:LinkedIn] Public search rate limited.")
                    return collected
                if resp.status_code == 200:
                    parsed = _parse_guest_cards(resp.text, location)
                    for item in parsed:
                        if item["job_url"] not in seen_urls:
                            seen_urls.add(item["job_url"])
                            collected.append(item)
                    if parsed:
                        break
                time.sleep(random.uniform(2.5, 4.5))
            except Exception as exc:
                print(f"[Scraper:LinkedIn] Guest fallback error: {exc}")

    return collected
