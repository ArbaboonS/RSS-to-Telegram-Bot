"""
High-level runner:
- fetch RSS feeds (feedparser)
- group similar items (merger)
- for each group: either synthesize (Gemini) or pick best
- translate/full render (Gemini)
- upload images to telegra.ph
- create telegra.ph page
- post telegra.ph link to target Telegram channel via Bot API
"""
import os
import feedparser
import sqlite3
from typing import List, Dict
from datetime import datetime, timedelta
import logging
from telegram import Bot

from translation_gemini import translate_text_full, synthesize_sources
from merger import cluster_and_pick
from telegraph_poster import ensure_images_in_html, create_telegraph_page

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
if not TELEGRAM_BOT_TOKEN:
    raise RuntimeError("Please set TELEGRAM_BOT_TOKEN environment variable")
bot = Bot(token=TELEGRAM_BOT_TOKEN)

DB_PATH = os.getenv("RSS_BOT_DB", "bot_settings.sqlite")

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
    CREATE TABLE IF NOT EXISTS feeds (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        url TEXT UNIQUE,
        last_fetch_ts TEXT
    );
    """
    )
    cur.execute("""
    CREATE TABLE IF NOT EXISTS channels (
        chat_id INTEGER PRIMARY KEY,
        last_post_ts TEXT
    );
    """
    )
    conn.commit()
    conn.close()

def list_feeds() -> List[str]:
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT url FROM feeds")
    rows = cur.fetchall()
    conn.close()
    return [r[0] for r in rows]

def fetch_recent_items(feed_url: str, since: datetime) -> List[Dict]:
    d = feedparser.parse(feed_url)
    items = []
    for e in d.entries:
        pub = getattr(e, "published_parsed", None)
        if pub:
            pub_dt = datetime(*pub[:6])
        else:
            pub_dt = datetime.utcnow()
        if pub_dt < since:
            continue
        items.append({
            "title": e.get("title",""),
            "summary": e.get("summary",""),
            "content": getattr(e, "content", [{"value": e.get("summary","") }])[0]["value"] if getattr(e, "content", None) else e.get("summary",""),
            "link": e.get("link",""),
            "published": pub_dt.isoformat(),
            "image": (e.get("media_content", [{}])[0].get("url")) if e.get("media_content") else None
        })
    return items

def gather_all_recent_items(hours_window: int = 24) -> List[Dict]:
    since = datetime.utcnow() - timedelta(hours=hours_window)
    feeds = list_feeds()
    all_items = []
    for f in feeds:
        try:
            items = fetch_recent_items(f, since)
            all_items.extend(items)
        except Exception as e:
            logging.exception("Error fetching feed %s: %s", f, e)
    return all_items

def process_and_post_daily(channel_chat_id: int, hours_window: int = 24, use_synthesis: bool = True, tone: str = "دوستانه", target_lang: str = "fa"):
    items = gather_all_recent_items(hours_window=hours_window)
    if not items:
        return
    clusters = cluster_and_pick(items)
    for cdata in clusters:
        cluster = cdata["cluster"]
        if use_synthesis and len(cluster) > 1:
            sources = []
            for idx, s in enumerate(cluster, start=1):
                sources.append(f"[Source {idx}] Title: {s.get('title')}\nLink: {s.get('link')}\n\n{s.get('content')}")
            html = synthesize_sources(sources, target_lang=target_lang, tone=tone)
        else:
            chosen = cdata["chosen"]
            raw_text = f"Title: {chosen.get('title')}\n\n{chosen.get('content')}\n\nLink: {chosen.get('link')}"
            html = translate_text_full(raw_text, target_lang=target_lang, tone=tone)
        image_urls = []
        for s in cluster:
            if s.get("image"):
                image_urls.append(s["image"])
        try:
            html_with_images, uploaded = ensure_images_in_html(html, image_urls)
            title = cluster[0].get("title")[:120]
            telegraph_url = create_telegraph_page(title, html_with_images)
            bot.send_message(chat_id=channel_chat_id, text=f"{title}\n\n{telegraph_url}", disable_web_page_preview=False)
        except Exception as e:
            logging.exception("Failed to post article: %s", e)
            bot.send_message(chat_id=channel_chat_id, text=f"(خطا در ساخت محتوای تلگراف) {cluster[0].get('title')}\n{cluster[0].get('link')}")