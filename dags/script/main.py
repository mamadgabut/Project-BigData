import logging
import json
from datetime import datetime, timedelta, timezone
from bs4 import BeautifulSoup

import time
import requests
from pathlib import Path
import sys

# Menambahkan folder script ke sys.path untuk impor modular
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.append(str(SCRIPT_DIR))

try:
    from db_connection import get_existing_urls_from_db
except ImportError:
    def get_existing_urls_from_db():
        return set()

logger = logging.getLogger(__name__)
WIB_TZ = timezone(timedelta(hours=7))
FAILED_OUTPUT_PATH = SCRIPT_DIR / "gagal.json"


def _format_error_log(error: Exception) -> str:
    """Membentuk pesan log error yang ringkas dan informatif."""
    if isinstance(error, requests.HTTPError) and error.response is not None:
        return f"HTTPError {error.response.status_code}: {error}"
    return f"{type(error).__name__}: {error}"


def save_failed_articles(
    failed_records: list[dict],
    output_path: Path | None = None,
) -> None:
    """Menambahkan daftar kegagalan scraping ke gagal.json tanpa menimpa data sebelumnya."""
    if not failed_records:
        return

    if output_path is None:
        output_path = FAILED_OUTPUT_PATH

    existing_failures = []
    if output_path.exists():
        try:
            with open(output_path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                if isinstance(loaded, list):
                    existing_failures = loaded
                elif loaded is not None:
                    existing_failures = [loaded]
        except (json.JSONDecodeError, OSError) as error:
            logger.warning(
                "Gagal membaca %s (%s), membuat daftar gagal baru.",
                output_path,
                error,
            )

    existing_failures.extend(failed_records)

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(existing_failures, f, indent=4, ensure_ascii=False)


def main():
    scrape_time = datetime.now(WIB_TZ).isoformat(timespec="seconds")
    failed_records = []

    try:
        index_urls = get_index(
            failed_records=failed_records,
            scrape_time=scrape_time,
        )
    except Exception as error:
        error_log = _format_error_log(error)
        logger.error("Gagal mengambil index berita: %s", error_log)
        failed_records.append(
            {
                "url": "https://voi.id/artikel/indeks",
                "waktu_scraping": scrape_time,
                "log": error_log,
            }
        )
        save_failed_articles(failed_records)
        return

    existing_urls = get_existing_urls_from_db()

    new_urls = list(
        dict.fromkeys(
            url for url in index_urls if url and url not in existing_urls
        )
    )

    print(f"Total link ditemukan: {len(index_urls)}, Link baru: {len(new_urls)}")

    if not new_urls:
        save_failed_articles(failed_records)
        print("Tidak ada berita baru.")
        return

    articles = []
    for url in new_urls:
        try:
            page = get_page(url)
            if not page.get("title") or not page.get("content"):
                raise ValueError(
                    "Judul atau konten artikel kosong setelah parsing."
                )
            articles.append(page)

        except Exception as error:
            error_log = _format_error_log(error)
            logger.warning("Gagal mengambil artikel %s: %s", url, error_log)
            failed_records.append(
                {
                    "url": url,
                    "waktu_scraping": scrape_time,
                    "log": error_log,
                }
            )
            continue

    save_failed_articles(failed_records)

    if not articles:
        print("Tidak ada artikel baru yang berhasil diambil.")
        return

    output_path = SCRIPT_DIR / "result.json"
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(articles, f, indent=4, ensure_ascii=False)


def get_index(failed_records=None, scrape_time=None):
    base_url = "https://voi.id"
    max_page = 20

    links = []
    for i in range(1, max_page + 1):
        url = f"{base_url}/artikel/indeks?channel=ALL&tanggal=&page={i}"
        try:
            soup = request(url)
        except Exception as error:
            error_log = _format_error_log(error)
            logger.warning(
                "Gagal mengambil halaman indeks %s: %s", url, error_log
            )
            if failed_records is not None:
                failed_records.append(
                    {
                        "url": url,
                        "waktu_scraping": scrape_time
                        or datetime.now(WIB_TZ).isoformat(timespec="seconds"),
                        "log": error_log,
                    }
                )
                continue
            raise

        for link in soup.select("h3.section-item-title a"):
            links.append(link.get("href"))

    return links 

def get_page(url):
    soup = request(url)
    title_element = soup.select_one("h1.mx-0.my-1.px-0")

    breadcrumb = [
        item.get_text(strip=True)
        for item in soup.select("ol.breadcrumb li")
        if item.get_text(strip=True) != "Home"
    ]

    paragraph = [
        p.get_text(strip=True)
        for p in soup.select("div.full-post-body")
    ]

    tags = [
        {
            "href": tag.get("href"),   
            "text": tag.get_text(strip=True)
        }
        for tag in soup.select("div.post-tags-section a")
    ]

    redaksi = [
        {
            "href": redaksi.select_one("a").get("href"),
            "text": redaksi.select_one("a").get_text(strip=True),
            "bagian": redaksi.select_one("small").get_text(strip=True)
        }
        for redaksi in soup.select("ul.editor-team-list li")
    ]

    published_element = soup.select_one("div.col span")

    published_time = (
        published_element.get_text(strip=True)
        if published_element else None
    )
    temp = {
        "url": url,
        "title": title_element.get_text(strip=True) if title_element else None,
        "kategori": breadcrumb[-1] if breadcrumb else None,
        "published_time": published_time,
        "content": ". ".join(paragraph),
        "tim_redaksi": redaksi,
        "tags": tags
    }
    return temp
    
def request(url):
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/131.0.0.0 Safari/537.36"
        ),
        "Accept": (
            "text/html,application/xhtml+xml,"
            "application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8"
        ),
        "Accept-Language": "id-ID,id;q=0.9,en-US;q=0.8,en;q=0.7",
        "Referer": "https://voi.id/",
        "Connection": "keep-alive",
    }

    try:
        time.sleep(3)

        response = requests.get(
            url,
            headers=headers,
            timeout=10,
        )

        response.raise_for_status()

    except requests.RequestException as error:
        logger.warning("Gagal mengambil %s: %s", url, error)
        raise

    soup = BeautifulSoup(response.text, "html.parser")

    return soup   

run_scraper = main

if __name__ == '__main__':
    main()