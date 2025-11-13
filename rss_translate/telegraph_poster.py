import requests
import os
from typing import List, Tuple

TELEGRAPH_TOKEN = os.getenv("TELEGRAPH_TOKEN")  # optional: if you want to create account via API
TELEGRAPH_UPLOAD_URL = "https://telegra.ph/upload"
TELEGRAPH_CREATE_URL = "https://api.telegra.ph/createPage"

def upload_image_to_telegra_ph(image_url: str) -> str:
    r = requests.get(image_url, stream=True, timeout=20)
    r.raise_for_status()
    files = {"file": ("img", r.content)}
    resp = requests.post(TELEGRAPH_UPLOAD_URL, files=files)
    resp.raise_for_status()
    data = resp.json()
    if isinstance(data, list) and data and "src" in data[0]:
        return "https://telegra.ph" + data[0]["src"]
    raise RuntimeError("Unexpected telegra.ph upload response: " + str(data))

def ensure_images_in_html(html: str, image_urls: List[str]) -> Tuple[str, List[str]]:
    uploaded = []
    new_html = html
    for url in image_urls:
        try:
            up = upload_image_to_telegra_ph(url)
            uploaded.append(up)
            new_html = new_html.replace(url, up, 1)
        except Exception as e:
            continue
    return new_html, uploaded

def create_telegraph_page(title: str, html_content: str, author_name: str = "RSS Bot", author_url: str = "") -> str:
    params = {
        "title": title,
        "author_name": author_name,
        "author_url": author_url,
        "content": html_content
    }
    if TELEGRAPH_TOKEN:
        params["access_token"] = TELEGRAPH_TOKEN
    resp = requests.post(TELEGRAPH_CREATE_URL, json=params)
    resp.raise_for_status()
    data = resp.json()
    if data.get("ok"):
        return data["result"]["url"]
    raise RuntimeError("Failed to create telegra.ph page: " + str(data))