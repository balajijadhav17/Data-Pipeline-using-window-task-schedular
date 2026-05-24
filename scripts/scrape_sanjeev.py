from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Set
from urllib.parse import urljoin, urlparse

try:
    import requests
    from bs4 import BeautifulSoup
except ImportError as exc:
    raise SystemExit(
        "Missing dependency. Install with:\n"
        "pip install requests beautifulsoup4"
    ) from exc

try:
    from zoneinfo import ZoneInfo
except Exception as exc:
    raise SystemExit("Python 3.9+ is required (zoneinfo module missing).") from exc


BASE_URL = "https://www.sanjeevkapoor.com"
LIST_URL_TEMPLATE = BASE_URL + "/veg?page={}"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; SanjeevKapoorPythonPipeline/1.0)"}

COLUMNS = [
    "recipe_name",
    "ingredients",
    "methods",
    "cuisines",
    "prep_time",
    "cook_time",
    "others",
]

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
DAILY_DIR = DATA_DIR / "daily"
STATE_FILE = DATA_DIR / "state_py.json"
CSV_FILE = DATA_DIR / "recipes_py.csv"


def ensure_dirs() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    DAILY_DIR.mkdir(parents=True, exist_ok=True)


def clean_text(value: str) -> str:
    return re.sub(r"\s+", " ", value or "").strip()


def load_state() -> Dict:
    ensure_dirs()
    if not STATE_FILE.exists():
        return {"seen_urls": [], "records": [], "last_run_at": None}
    with STATE_FILE.open("r", encoding="utf-8") as file:
        state = json.load(file)
    state.setdefault("seen_urls", [])
    state.setdefault("records", [])
    return state


def save_state(state: Dict) -> None:
    state["last_run_at"] = datetime.now(tz=ZoneInfo("Asia/Kolkata")).isoformat()
    with STATE_FILE.open("w", encoding="utf-8") as file:
        json.dump(state, file, ensure_ascii=False, indent=2)


def write_csv(path: Path, rows: List[Dict]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow({col: row.get(col, "") for col in COLUMNS})


def fetch_html(url: str, timeout: int = 30) -> str:
    response = requests.get(url, headers=HEADERS, timeout=timeout)
    response.raise_for_status()
    return response.text


def normalize_recipe_url(href: str) -> Optional[str]:
    if not href:
        return None
    url = urljoin(BASE_URL, href.split("#")[0].split("?")[0])
    parsed = urlparse(url)
    if parsed.netloc != urlparse(BASE_URL).netloc:
        return None
    if "/Recipe/" not in parsed.path:
        return None
    return f"{parsed.scheme}://{parsed.netloc}{parsed.path}"


def extract_recipe_links(list_html: str) -> List[str]:
    soup = BeautifulSoup(list_html, "html.parser")
    links: Set[str] = set()
    for a_tag in soup.find_all("a", href=True):
        url = normalize_recipe_url(a_tag["href"])
        if url:
            links.add(url)
    return sorted(links)


def extract_table_map(soup: BeautifulSoup) -> Dict[str, str]:
    values: Dict[str, str] = {}
    post_container = soup.select_one("#post-container") or soup
    table = post_container.find("table")
    if not table:
        return values

    for row in table.find_all("tr"):
        cells = row.find_all("td")
        if len(cells) >= 2:
            key = clean_text(cells[0].get_text(" ", strip=True)).lower()
            value = clean_text(cells[1].get_text(" ", strip=True))
            values[key] = value
    return values


def list_after_h2(soup: BeautifulSoup, heading_text: str) -> List[str]:
    for h2 in soup.find_all("h2"):
        if clean_text(h2.get_text(" ", strip=True)).lower() == heading_text.lower():
            sibling = h2.find_next_sibling()
            while sibling and getattr(sibling, "name", None) not in ("ul", "ol"):
                sibling = sibling.find_next_sibling()
            if sibling and sibling.name in ("ul", "ol"):
                return [clean_text(li.get_text(" ", strip=True)) for li in sibling.find_all("li")]
    return []


def parse_recipe(recipe_url: str, html: str) -> Dict[str, str]:
    soup = BeautifulSoup(html, "html.parser")

    recipe_name = ""
    h1_tag = soup.find("h1")
    if h1_tag:
        recipe_name = clean_text(h1_tag.get_text(" ", strip=True))
    if not recipe_name:
        og_tag = soup.find("meta", attrs={"property": "og:title"})
        if og_tag and og_tag.get("content"):
            recipe_name = clean_text(str(og_tag["content"]))

    table = extract_table_map(soup)
    ingredients = list_after_h2(soup, "Ingredients")
    methods = list_after_h2(soup, "Method")

    others = table.get("others", "")
    if not others:
        extra = []
        for key, value in table.items():
            if key not in {"main ingredients", "cuisine", "prep time", "cook time", "others"}:
                extra.append(f"{key}: {value}")
        others = "; ".join(extra)

    return {
        "recipe_name": recipe_name,
        "ingredients": " | ".join(ingredients),
        "methods": " | ".join(methods),
        "cuisines": table.get("cuisine", ""),
        "prep_time": table.get("prep time", ""),
        "cook_time": table.get("cook time", ""),
        "others": others,
        "_url": recipe_url,
    }


def run_pipeline(start_page: int, max_pages: int, delay_sec: float) -> Dict[str, str]:
    state = load_state()
    seen_urls = set(state.get("seen_urls", []))
    all_links: Set[str] = set()

    print(f"Starting: start_page={start_page}, max_pages={max_pages}, delay={delay_sec}s")

    for page in range(start_page, start_page + max_pages):
        url = LIST_URL_TEMPLATE.format(page)
        try:
            html = fetch_html(url)
            links = extract_recipe_links(html)
            print(f"Page {page}: {len(links)} links")
            all_links.update(links)
            if page > start_page and not links:
                break
            if delay_sec:
                time.sleep(delay_sec)
        except Exception as exc:
            print(f"Page {page} failed: {exc}")

    new_links = [link for link in sorted(all_links) if link not in seen_urls]
    print(f"Total discovered: {len(all_links)}")
    print(f"New links: {len(new_links)}")

    new_records: List[Dict[str, str]] = []
    for index, recipe_url in enumerate(new_links, start=1):
        try:
            html = fetch_html(recipe_url)
            record = parse_recipe(recipe_url, html)
            if record.get("recipe_name"):
                state["records"].append({k: v for k, v in record.items() if k in COLUMNS})
                new_records.append({k: v for k, v in record.items() if k in COLUMNS})
                seen_urls.add(recipe_url)
                print(f"[{index}/{len(new_links)}] Added: {record['recipe_name']}")
            else:
                print(f"[{index}/{len(new_links)}] Skipped (no name): {recipe_url}")
            if delay_sec:
                time.sleep(delay_sec)
        except Exception as exc:
            print(f"[{index}/{len(new_links)}] Failed: {recipe_url} -> {exc}")

    state["seen_urls"] = sorted(seen_urls)
    save_state(state)
    write_csv(CSV_FILE, state["records"])

    ist_date = datetime.now(ZoneInfo("Asia/Kolkata")).strftime("%Y-%m-%d")
    daily_path = DAILY_DIR / f"new_{ist_date}.csv"
    # Always create daily file. If no new rows, it will contain header only.
    write_csv(daily_path, new_records)

    print("\nRun complete")
    print(f"New rows added: {len(new_records)}")
    print(f"Total rows: {len(state['records'])}")
    print(f"Full CSV: {CSV_FILE}")
    print(f"State: {STATE_FILE}")
    print(f"Daily CSV: {daily_path}")

    return {
        "new_rows": str(len(new_records)),
        "total_rows": str(len(state["records"])),
        "csv_file": str(CSV_FILE),
        "state_file": str(STATE_FILE),
        "daily_file": str(daily_path),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Sanjeev Kapoor daily scraper (Python).")
    parser.add_argument("--start-page", type=int, default=1)
    parser.add_argument("--max-pages", type=int, default=20)
    parser.add_argument("--delay-sec", type=float, default=0.9)
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    if args.start_page < 1:
        raise SystemExit("--start-page must be >= 1")
    if args.max_pages < 1:
        raise SystemExit("--max-pages must be >= 1")
    if args.delay_sec < 0:
        raise SystemExit("--delay-sec must be >= 0")

    result = run_pipeline(
        start_page=args.start_page,
        max_pages=args.max_pages,
        delay_sec=args.delay_sec,
    )
    if not result:
        sys.exit(1)
