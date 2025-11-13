import os
import time
import requests
from typing import List, Optional

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")  # نگه‌داری محرمانه
GEMINI_ENDPOINT = os.getenv("GEMINI_ENDPOINT", "https://api.generative.googleapis.com/v1beta2/models/gemini-1.5")  # قابل تغییر
MAX_RETRIES = 3
RETRY_BACKOFF = 2.0

if not GEMINI_API_KEY:
    raise RuntimeError("Please set GEMINI_API_KEY environment variable")

def _call_gemini(prompt: str, max_tokens: int = 2000, temperature: float = 0.2) -> str:
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {GEMINI_API_KEY}"
    }
    body = {
        "prompt": prompt,
        "max_output_tokens": max_tokens,
        "temperature": temperature
    }
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            resp = requests.post(GEMINI_ENDPOINT + ":predict", json=body, headers=headers, timeout=60)
            resp.raise_for_status()
            data = resp.json()
            if "candidates" in data and data["candidates"]:
                return data["candidates"][0].get("content", "").strip()
            if "predictions" in data and data["predictions"]:
                return data["predictions"][0].get("content", "").strip()
            return str(data)
        except Exception as e:
            if attempt == MAX_RETRIES:
                raise
            time.sleep(RETRY_BACKOFF * attempt)

def build_translation_prompt(text: str, target_lang: str = "fa", tone: Optional[str] = None, source_hint: Optional[str] = None) -> str:
    tone_part = f"Use the following tone: {tone}. " if tone else ""
    src_part = f"Source language: {source_hint}. " if source_hint else ""
    prompt = (
        f"You are an expert translator and news editor. {src_part}"
        f"Translate the following article into {target_lang}. {tone_part}"
        "Preserve factual information, titles, headings, links, and image captions. Produce a clean, reader-friendly HTML output suitable for posting to telegra.ph. "
        "If multiple sections exist (title, summary, body), label and separate them in the output. If images are present, keep their URLs in <img src='...'> tags.\n\n"
        f"Input:\n{text}\n\nOutput (HTML):"
    )
    return prompt

def translate_text_full(text: str, target_lang: str = "fa", tone: Optional[str] = None, source_hint: Optional[str] = None) -> str:
    prompt = build_translation_prompt(text, target_lang=target_lang, tone=tone, source_hint=source_hint)
    return _call_gemini(prompt, max_tokens=3000, temperature=0.2)

def synthesize_sources(sources: List[str], target_lang: str = "fa", tone: Optional[str] = None) -> str:
    joined = "\n\n---SOURCE_BREAK---\n\n".join(sources)
    prompt = (
        "You are an investigative news editor. Given multiple source excerpts separated by '---SOURCE_BREAK---', "
        "create a single coherent, accurate and consolidated article that: "
        f"- is translated to {target_lang} (if not already), uses tone: {tone or 'neutral'}. "
        "- merges facts, avoids duplicates, cites sources inline as [Source 1], [Source 2], etc., and preserves image URLs when present. "
        "If sources disagree, note the discrepancy clearly. Output must be HTML suitable for telegra.ph with title and body.\n\n"
        f"Input:\n{joined}\n\nOutput (HTML):"
    )
    return _call_gemini(prompt, max_tokens=4000, temperature=0.2)