import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOPICS_PATH = ROOT / "topics.json"
PAGES_PATH = ROOT / "data" / "pages.json"
CONFIG_PATH = ROOT / "config.json"


def load_json(path: Path, default):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _post_json(url: str, headers: dict, payload: dict, timeout: int = 60) -> dict:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", **headers},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def call_ai(prompt: str) -> str:
    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
    groq_key = os.environ.get("GROQ_API_KEY", "").strip()
    openrouter_key = os.environ.get("OPENROUTER_API_KEY", "").strip()

    errors = []

    if gemini_key:
        try:
            url = (
                "https://generativelanguage.googleapis.com/v1beta/models/"
                f"gemini-2.5-flash:generateContent?key={gemini_key}"
            )
            res = _post_json(
                url,
                {},
                {
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"responseMimeType": "application/json"},
                },
            )
            return res["candidates"][0]["content"]["parts"][0]["text"]
        except Exception as exc:
            errors.append(f"Gemini: {exc}")

    if groq_key:
        try:
            res = _post_json(
                "https://api.groq.com/openai/v1/chat/completions",
                {"Authorization": f"Bearer {groq_key}"},
                {
                    "model": "llama-3.3-70b-versatile",
                    "messages": [{"role": "user", "content": prompt}],
                    "response_format": {"type": "json_object"},
                },
            )
            return res["choices"][0]["message"]["content"]
        except Exception as exc:
            errors.append(f"Groq: {exc}")

    if openrouter_key:
        try:
            res = _post_json(
                "https://openrouter.ai/api/v1/chat/completions",
                {"Authorization": f"Bearer {openrouter_key}"},
                {
                    "model": "meta-llama/llama-3.3-70b-instruct:free",
                    "messages": [{"role": "user", "content": prompt}],
                },
            )
            return res["choices"][0]["message"]["content"]
        except Exception as exc:
            errors.append(f"OpenRouter: {exc}")

    raise RuntimeError("No AI provider succeeded. " + " | ".join(errors))


def extract_json(raw: str) -> dict | list:
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return json.loads(cleaned)


def generate_page(topic: dict) -> dict:
    prompt = f"""Generate a detailed, objective software/tool comparison in strict JSON for "{topic['title']}" ({topic['a']} vs {topic['b']}) in category "{topic['category']}".
Return ONLY a JSON object with this exact schema:
{{
  "meta_description": "140-155 char SEO description",
  "summary": "2-3 sentence executive summary",
  "comparison_rows": [
    {{"feature": "Pricing / Free Tier", "a": "...", "b": "..."}},
    {{"feature": "Best For", "a": "...", "b": "..."}},
    {{"feature": "Learning Curve", "a": "...", "b": "..."}},
    {{"feature": "Performance & Limits", "a": "...", "b": "..."}},
    {{"feature": "Ecosystem & Integrations", "a": "...", "b": "..."}}
  ],
  "pros_a": ["point 1", "point 2", "point 3"],
  "cons_a": ["point 1", "point 2"],
  "pros_b": ["point 1", "point 2", "point 3"],
  "cons_b": ["point 1", "point 2"],
  "verdict": "Clear recommendation on when to pick {topic['a']} vs {topic['b']}.",
  "faqs": [
    {{"q": "Which is better for beginners?", "a": "..."}},
    {{"q": "Which has a better free tier?", "a": "..."}},
    {{"q": "Can I migrate between {topic['a']} and {topic['b']}?", "a": "..."}}
  ]
}}"""
    parsed = extract_json(call_ai(prompt))
    return {
        "slug": topic["slug"],
        "title": topic["title"],
        "category": topic["category"],
        "a": topic["a"],
        "b": topic["b"],
        "published_at": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        **parsed,
    }


def replenish_topics(existing_slugs: set[str], count: int = 15) -> list[dict]:
    prompt = f"""Generate {count} high-search-intent "Tool A vs Tool B" comparison topics for developers, AI builders, or SaaS users.
Avoid these existing slugs: {sorted(existing_slugs)[:80]}
Return ONLY a JSON object: {{"topics": [{{"slug": "tool-a-vs-tool-b", "title": "Tool A vs Tool B", "category": "Category", "a": "Tool A", "b": "Tool B"}}]}}"""
    parsed = extract_json(call_ai(prompt))
    items = parsed.get("topics", []) if isinstance(parsed, dict) else parsed
    out = []
    for item in items:
        slug = re.sub(r"[^a-z0-9-]+", "-", item["slug"].lower()).strip("-")
        if slug and slug not in existing_slugs:
            item["slug"] = slug
            out.append(item)
            existing_slugs.add(slug)
    return out


def main() -> int:
    config = load_json(CONFIG_PATH, {})
    limit = int(config.get("pages_per_run", 5))
    topics = load_json(TOPICS_PATH, [])
    pages = load_json(PAGES_PATH, [])
    existing_slugs = {p["slug"] for p in pages} | {t["slug"] for t in topics}

    if len(topics) < limit:
        print(f"Queue low ({len(topics)}). Generating new topics...")
        topics.extend(replenish_topics(existing_slugs, count=15))

    batch = [t for t in topics if t["slug"] not in {p["slug"] for p in pages}][:limit]
    remaining = [t for t in topics if t not in batch]

    generated = 0
    for topic in batch:
        try:
            print(f"Generating: {topic['title']}")
            pages.append(generate_page(topic))
            generated += 1
        except Exception as exc:
            print(f"Failed {topic['slug']}: {exc}", file=sys.stderr)
            remaining.append(topic)

    save_json(PAGES_PATH, pages)
    save_json(TOPICS_PATH, remaining)
    print(f"Done. Generated {generated} pages. Total pages: {len(pages)}. Queue left: {len(remaining)}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
