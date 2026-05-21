"""
Boericke's Homoeopathic Materia Medica Scraper
Scrapes http://homeoint.org/books/boericmm/ → boericke_remedies.json

Page structure (confirmed from live HTML):
  <blockquote>
    <b>SITE HEADER</b>   ← skip
    <b>REMEDY NAME\nCommon Name</b>   ← full_name + common_name
    <p> general text </p>
    <b>Head.--</b> section text
    <b>Stomach.--</b> section text
    ...
    <b>Relationship.--</b> relationships text
    <b>Dose.--</b> dose text
    <b>Copyright...</b>   ← skip
  </blockquote>
"""

import json
import logging
import os
import re
import time
from typing import Optional

import requests
from bs4 import BeautifulSoup, NavigableString, Tag

# ── Config ───────────────────────────────────────────────────────────────────
BASE_URL   = "http://homeoint.org/books/boericmm/"
OUTPUT_FILE = "boericke_remedies.json"
FAILED_FILE = "failed_urls.txt"
DELAY      = 0.75          # seconds between requests
TEST_MODE  = False         # True = letter A only; False = full A–Z

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger(__name__)

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; BoerickeBot/1.0)"}

# Strings that mark the site header bold tag — skip these
SITE_HEADER_RE = re.compile(r"MATERIA MEDICA|Presented by|M.di-T|Copyright", re.I)

# Section heading pattern: "Word.--" or "Two Words.--"
SECTION_HEAD_RE = re.compile(
    r"^([A-Z][A-Za-z\s/&\(\)]{1,40}?)\s*[\.\-]{1,3}\s*$"
)

# Relationship section key variants
REL_KEYS = {"relationship", "relationships", "relations"}


# ── Helpers ───────────────────────────────────────────────────────────────────
def _normalize_section_name(raw: str) -> str:
    """
    Convert:
    Head -> Head
    STOMACH -> Stomach
    Female -> Female
    """
    name = re.sub(r"[.\-–—]+$", "", raw).strip()

    if name.isupper():
        return name.title()

    return name
def _clean(text: str) -> str:
    """Collapse whitespace and strip."""
    return " ".join(text.split()).strip()


def _get_text(node) -> str:
    """Clean text from any BS4 node."""
    return _clean(node.get_text(" "))


# ── HTTP ──────────────────────────────────────────────────────────────────────

def fetch_url(url: str, session: requests.Session) -> Optional[str]:
    """
    GET url, return HTML string or None on error.
    Logs failures to failed_urls.txt.
    """
    try:
        resp = session.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        resp.encoding = resp.apparent_encoding or "utf-8"
        return resp.text
    except requests.RequestException as exc:
        log.error("FETCH FAIL: %s — %s", url, exc)
        _log_failed(url)
        return None


# ── Letter index ──────────────────────────────────────────────────────────────

def fetch_letter_index(letter: str, session: requests.Session) -> Optional[str]:
    """
    Fetch letter index page (e.g. a.htm).
    Returns raw HTML or None.
    """
    url = f"{BASE_URL}{letter.lower()}.htm"
    return fetch_url(url, session)


def parse_remedy_links(html: str, letter: str) -> list[dict]:
    """
    Extract remedy abbreviation + URL pairs from a letter index page.
    Links are inside <blockquote><a href=...> tags.
    Returns list of {abbreviation, url}.
    """
    soup = BeautifulSoup(html, "html.parser")
    results = []
    seen = set()

    for bq in soup.find_all("blockquote"):
        for a_tag in bq.find_all("a", href=True):
            href: str = a_tag["href"].strip()
            abbrev: str = _clean(a_tag.get_text()).upper()

            # Skip nav links: single letters, MAIN, INDEX, empty
            if not abbrev or len(abbrev) <= 1:
                continue
            if abbrev in ("MAIN", "INDEX", "HOME", "NEXT", "PREV", "PREVIOUS"):
                continue
            # Must link into the remedy subdirectory (e.g. a/abies-c.htm)
            if "/" not in href and not href.startswith("http"):
                continue

            full_url = href if href.startswith("http") else BASE_URL + href.lstrip("/")

            if full_url in seen:
                continue
            seen.add(full_url)

            results.append({"abbreviation": abbrev, "url": full_url})

    return results


# ── Remedy page parser ────────────────────────────────────────────────────────

def _is_site_noise(text: str) -> bool:
    """True if bold text is site header/footer, not a remedy element."""
    return bool(SITE_HEADER_RE.search(text))


def _parse_section_name(bold_text: str) -> Optional[str]:
    """
    'Head.--'      → 'Head'
    'Stomach.--'   → 'Stomach'
    'Relationship.--' → 'Relationship'
    Returns None if not a section heading.
    """
    txt = bold_text.strip()
    m = re.match(r"^([A-Z][A-Za-z\s/&\(\)]{1,40}?)\s*[.\-–—]{1,3}\s*$", txt)
    if m:
        return m.group(1).strip()
    return None
def _normalize_section_name(raw: str) -> str:
    """
    Convert:
    Head -> Head
    STOMACH -> Stomach
    Female -> Female
    """
    name = re.sub(r"[.\-–—]+$", "", raw).strip()

    if name.isupper():
        return name.title()

    return name

def scrape_remedy_page(
    url: str, letter: str, abbreviation: str, session: requests.Session
) -> Optional[dict]:
    """
    Fetch and parse a single remedy page.
    Returns remedy dict matching the required schema, or None on failure.
    """
    html = fetch_url(url, session)
    if html is None:
        return None

    soup = BeautifulSoup(html, "html.parser")

    for tag in soup(["script", "style"]):
        tag.decompose()

    body = soup.find("body") or soup

    # ---------------- Full name and common name ----------------
    full_name = abbreviation
    common_name = None

    title_font = body.find("font", {"size": "5", "color": "#800000"})

    if title_font:
        full_name = _clean(title_font.get_text(" "))

        title_p = title_font.find_parent("p")
        if title_p:
            title_text = _clean(title_p.get_text(" "))
            title_text = title_text.replace(full_name, "").strip()

            if title_text:
                common_name = title_text

    # ---------------- General and sections ----------------
    general_parts: list[str] = []
    sections: dict[str, str] = {}
    current_section: Optional[str] = None

    paragraphs = body.find_all("p", align="justify")

    for p in paragraphs:
        text = _clean(p.get_text(" "))

        if not text:
            continue

        # Matches: Head.-- text, Stomach.-- text, Dose.-- text
        match = re.match(r"^([A-Za-z /&()]+)\.--\s*(.*)", text)

        if match:
            section_name = _normalize_section_name(match.group(1))
            section_text = _clean(match.group(2))

            current_section = section_name

            if current_section in sections:
                sections[current_section] += " " + section_text
            else:
                sections[current_section] = section_text

        else:
            if current_section is None:
                general_parts.append(text)
            else:
                sections[current_section] += " " + text

    general = _clean(" ".join(general_parts))

    # ---------------- Relationships ----------------
    relationships = None

    for key in list(sections.keys()):
        if key.lower() in ("relationships", "relationship", "relations"):
            relationships = sections.pop(key)
            break

    # Sometimes relationship text appears as "Compare:"
    if relationships is None:
        for key in list(sections.keys()):
            if sections[key].lower().startswith("compare:"):
                relationships = sections.pop(key)
                break

    return {
        "abbreviation": abbreviation.upper(),
        "full_name": full_name,
        "common_name": common_name if common_name else None,
        "source_url": url,
        "letter": letter.upper(),
        "general": general,
        "sections": sections,
        "relationships": relationships,


}

# ── Persistence ───────────────────────────────────────────────────────────────

def load_existing_data() -> tuple[list[dict], set[str]]:
    """
    Load boericke_remedies.json if it exists.
    Returns (list_of_remedies, set_of_already_scraped_urls).
    """
    if not os.path.exists(OUTPUT_FILE):
        return [], set()
    with open(OUTPUT_FILE, "r", encoding="utf-8") as f:
        data: list[dict] = json.load(f)
    scraped_urls = {r["source_url"] for r in data}
    return data, scraped_urls


def save_output(remedies: list[dict]) -> None:
    """Write remedy list to OUTPUT_FILE as pretty JSON."""
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(remedies, f, ensure_ascii=False, indent=2)


def _log_failed(url: str) -> None:
    """Append url to failed_urls.txt."""
    with open(FAILED_FILE, "a", encoding="utf-8") as f:
        f.write(url + "\n")


# ── Main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    """
    Crawl all letter pages, scrape every remedy, save incrementally.
    Resumable: skips URLs already in boericke_remedies.json.
    """
    remedies, scraped_urls = load_existing_data()
    log.info("Loaded %d existing remedies.", len(remedies))

    # Create empty failed_urls.txt if missing
    if not os.path.exists(FAILED_FILE):
        open(FAILED_FILE, "w").close()

    session = requests.Session()
    TEST_MODE=False
    letters = "A" if TEST_MODE else "ABCDEFGHIJKLMNOPQRSTUVWXYZ"

    for letter in letters:
        log.info("\n── Letter %s ──", letter)

        html = fetch_letter_index(letter, session)
        time.sleep(DELAY)
        if not html:
            log.error("SKIP letter %s — index fetch failed.", letter)
            continue

        links = parse_remedy_links(html, letter)
        total = len(links)
        log.info("Found %d remedies under %s.", total, letter)

        for idx, item in enumerate(links, 1):
            url    = item["url"]
            abbrev = item["abbreviation"]

            if url in scraped_urls:
                log.info("[%s] SKIP %s (already scraped)", letter, abbrev)
                continue

            remedy = scrape_remedy_page(url, letter, abbrev, session)
            time.sleep(DELAY)

            if remedy is None:
                log.error("[%s] FAIL %s — %s", letter, abbrev, url)
                continue          # _log_failed already called inside fetch_url

            remedies.append(remedy)
            scraped_urls.add(url)
            save_output(remedies)  # save after every remedy = resumable

            log.info(
                "[%s] Scraped %d/%d - %s",
                letter, idx, total, remedy["full_name"]
            )

    log.info("\nDONE. Total remedies: %d", len(remedies))
    log.info("Output → %s", OUTPUT_FILE)


if __name__ == "__main__":
    main()
