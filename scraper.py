import os
import time

import requests
from bs4 import BeautifulSoup

ACCOUNT_ID = os.getenv("CLOUDFLARE_ACCOUNT_ID")
API_TOKEN = os.getenv("CLOUDFLARE_API_TOKEN")

BASE_URL = (
    "https://api.cloudflare.com/client/v4/accounts/"
    + str(ACCOUNT_ID)
    + "/browser-rendering/crawl"
)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
}

MAX_WAIT_SECONDS = 90


def start_crawl(url):

    headers = {
        "Authorization": "Bearer " + str(API_TOKEN),
        "Content-Type": "application/json"
    }

    payload = {
        "url": url,
        "limit": 20,
        "depth": 2,
        "formats": ["markdown"],
        "render": False
    }

    response = requests.post(BASE_URL, headers=headers, json=payload, timeout=30)

    data = response.json()

    if not data.get("success"):
        raise Exception("Cloudflare API error: " + str(data))

    return data["result"]


def get_results(job_id):

    headers = {
        "Authorization": "Bearer " + str(API_TOKEN)
    }

    url = BASE_URL + "/" + str(job_id)
    waited = 0

    while waited <= MAX_WAIT_SECONDS:

        response = requests.get(url, headers=headers, timeout=30)

        data = response.json()

        if not data.get("success"):
            raise Exception("Cloudflare API error: " + str(data))

        status = data["result"]["status"]

        if status == "completed":
            return data["result"]["records"]

        if status in ["errored", "cancelled_due_to_limits"]:
            raise Exception("Crawl failed: " + str(data))

        time.sleep(5)
        waited += 5

    raise Exception("Crawl timed out")


def simple_scrape(url):

    response = requests.get(url, headers=HEADERS, timeout=20)

    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")

    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()

    elements = soup.find_all(["h1", "h2", "h3", "p", "li"])

    return " ".join(
        el.get_text(" ", strip=True)
        for el in elements
        if el.get_text(strip=True)
    )


def scrape_url(url):

    if ACCOUNT_ID and API_TOKEN:
        try:
            job_id = start_crawl(url)
            records = get_results(job_id)
            texts = [r.get("markdown", "") for r in records]
            texts = [t for t in texts if t]
            if texts:
                return " ".join(texts)
        except Exception:
            pass

    return simple_scrape(url)
