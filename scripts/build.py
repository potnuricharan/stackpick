import html
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.json"
PAGES_PATH = ROOT / "data" / "pages.json"
DIST_DIR = ROOT / "dist"


CSS = """
:root { --bg: #0b0f19; --card: #131a2a; --text: #e5e7eb; --muted: #9ca3af; --accent: #38bdf8; --border: #243047; }
* { box-sizing: border-box; }
body { margin: 0; font-family: system-ui, -apple-system, sans-serif; background: var(--bg); color: var(--text); line-height: 1.6; }
a { color: var(--accent); text-decoration: none; }
a:hover { text-decoration: underline; }
.wrap { max-width: 920px; margin: 0 auto; padding: 24px 16px; }
header { border-bottom: 1px solid var(--border); padding-bottom: 16px; margin-bottom: 28px; display: flex; justify-content: space-between; align-items: baseline; flex-wrap: wrap; gap: 12px; }
.brand { font-size: 1.35rem; font-weight: 700; color: #fff; }
.tag { color: var(--muted); font-size: 0.92rem; }
.card { background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 20px; margin-bottom: 20px; }
.grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 16px; }
table { width: 100%; border-collapse: collapse; margin: 16px 0; background: var(--card); border-radius: 8px; overflow: hidden; }
th, td { padding: 12px 14px; border-bottom: 1px solid var(--border); text-align: left; vertical-align: top; }
th { background: #182238; color: #fff; }
.badge { display: inline-block; padding: 2px 10px; border-radius: 999px; background: #1e293b; color: var(--accent); font-size: 0.8rem; }
.cta { display: inline-block; background: var(--accent); color: #082f49; font-weight: 700; padding: 10px 18px; border-radius: 8px; margin-top: 8px; }
footer { border-top: 1px solid var(--border); margin-top: 40px; padding-top: 20px; color: var(--muted); font-size: 0.88rem; }
"""


def esc(val: str) -> str:
    return html.escape(str(val), quote=True)


def adsense_head(cfg: dict) -> str:
    client = cfg.get("adsense_client", "").strip()
    if not client:
        return ""
    return (
        f'<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={esc(client)}" '
        'crossorigin="anonymous"></script>'
    )


def adsense_unit(cfg: dict) -> str:
    client = cfg.get("adsense_client", "").strip()
    slot = cfg.get("adsense_slot", "").strip()
    if not client or not slot:
        return ""
    return (
        f'<div class="card"><ins class="adsbygoogle" style="display:block" '
        f'data-ad-client="{esc(client)}" data-ad-slot="{esc(slot)}" '
        'data-ad-format="auto" data-full-width-responsive="true"></ins>'
        '<script>(adsbygoogle = window.adsbygoogle || []).push({});</script></div>'
    )


def layout(title: str, desc: str, canonical: str, body: str, cfg: dict, schema_json: str = "") -> str:
    schema_tag = f'<script type="application/ld+json">{schema_json}</script>' if schema_json else ""
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta name="google-site-verification" content="qVXeQuK9S4n-mczRjZy0u30jHop0TgBypMkqwF0fmeI">
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(desc)}">
  <link rel="canonical" href="{esc(canonical)}">
  <style>{CSS}</style>
  {adsense_head(cfg)}
  {schema_tag}
</head>
<body>
  <div class="wrap">
    <header>
      <a class="brand" href="/">{esc(cfg['site_name'])}</a>
      <span class="tag">{esc(cfg['site_tagline'])}</span>
    </header>
    {body}
    <footer>
      <p>&copy; {esc(cfg['site_name'])} &middot; <a href="/sitemap.xml">Sitemap</a> &middot; <a href="/rss.xml">RSS</a></p>
    </footer>
  </div>
</body>
</html>"""


def render_page(page: dict, all_pages: list[dict], cfg: dict) -> str:
    base = cfg["base_url"].rstrip("/")
    canonical = f"{base}/{page['slug']}/"
    rows = "".join(
        f"<tr><td><strong>{esc(r['feature'])}</strong></td><td>{esc(r['a'])}</td><td>{esc(r['b'])}</td></tr>"
        for r in page.get("comparison_rows", [])
    )
    pros_a = "".join(f"<li>{esc(x)}</li>" for x in page.get("pros_a", []))
    cons_a = "".join(f"<li>{esc(x)}</li>" for x in page.get("cons_a", []))
    pros_b = "".join(f"<li>{esc(x)}</li>" for x in page.get("pros_b", []))
    cons_b = "".join(f"<li>{esc(x)}</li>" for x in page.get("cons_b", []))
    faqs_html = "".join(
        f"<div class='card'><h3>{esc(f['q'])}</h3><p>{esc(f['a'])}</p></div>"
        for f in page.get("faqs", [])
    )

    related = [p for p in all_pages if p["slug"] != page["slug"]][:6]
    related_html = "".join(
        f"<li><a href='/{esc(p['slug'])}/'>{esc(p['title'])}</a></li>" for p in related
    )

    aff = cfg.get("affiliate_links", {}).get("overrides", {})
    cta_buttons = []
    for name in (page["a"], page["b"]):
        url = aff.get(name.lower())
        if url:
            cta_buttons.append(f"<a class='cta' rel='nofollow sponsored' href='{esc(url)}'>Try {esc(name)}</a>")
    cta_block = f"<p style='display:flex;gap:12px;flex-wrap:wrap'>{''.join(cta_buttons)}</p>" if cta_buttons else ""

    faq_schema = json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {
                    "@type": "Question",
                    "name": f["q"],
                    "acceptedAnswer": {"@type": "Answer", "text": f["a"]},
                }
                for f in page.get("faqs", [])
            ],
        },
        ensure_ascii=False,
    )

    body = f"""
<span class="badge">{esc(page['category'])}</span>
<h1>{esc(page['title'])}</h1>
<p class="tag">Updated {esc(page.get('published_at', ''))}</p>
<div class="card"><p>{esc(page.get('summary', ''))}</p>{cta_block}</div>
{adsense_unit(cfg)}
<h2>Side-by-Side Comparison</h2>
<table>
  <thead><tr><th>Feature</th><th>{esc(page['a'])}</th><th>{esc(page['b'])}</th></tr></thead>
  <tbody>{rows}</tbody>
</table>
<div class="grid">
  <div class="card"><h3>{esc(page['a'])} Pros</h3><ul>{pros_a}</ul><h3>Cons</h3><ul>{cons_a}</ul></div>
  <div class="card"><h3>{esc(page['b'])} Pros</h3><ul>{pros_b}</ul><h3>Cons</h3><ul>{cons_b}</ul></div>
</div>
<div class="card"><h2>Verdict</h2><p>{esc(page.get('verdict', ''))}</p></div>
<h2>Frequently Asked Questions</h2>
{faqs_html}
<div class="card"><h3>More Comparisons</h3><ul>{related_html}</ul></div>
"""
    return layout(f"{page['title']} | {cfg['site_name']}", page.get("meta_description", ""), canonical, body, cfg, faq_schema)


def render_index(pages: list[dict], cfg: dict) -> str:
    base = cfg["base_url"].rstrip("/")
    cards = "".join(
        f"<div class='card'><span class='badge'>{esc(p['category'])}</span>"
        f"<h2><a href='/{esc(p['slug'])}/'>{esc(p['title'])}</a></h2>"
        f"<p>{esc(p.get('meta_description', ''))}</p></div>"
        for p in reversed(pages)
    )
    if not cards:
        cards = "<div class='card'><p>No comparisons generated yet. Run the generator workflow.</p></div>"
    body = f"<h1>Latest Comparisons</h1><div class='grid'>{cards}</div>"
    return layout(cfg["site_name"], cfg["site_tagline"], f"{base}/", body, cfg)


def build() -> None:
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    pages = json.loads(PAGES_PATH.read_text(encoding="utf-8")) if PAGES_PATH.exists() else []
    base = cfg["base_url"].rstrip("/")

    if DIST_DIR.exists():
        shutil.rmtree(DIST_DIR)
    DIST_DIR.mkdir(parents=True, exist_ok=True)

    static_dir = ROOT / "static"
    if static_dir.exists():
        for item in static_dir.iterdir():
            if item.is_file():
                shutil.copy2(item, DIST_DIR / item.name)

    (DIST_DIR / "index.html").write_text(render_index(pages, cfg), encoding="utf-8")

    urls = [f"{base}/"]
    rss_items = []
    for p in pages:
        pdir = DIST_DIR / p["slug"]
        pdir.mkdir(parents=True, exist_ok=True)
        (pdir / "index.html").write_text(render_page(p, pages, cfg), encoding="utf-8")
        loc = f"{base}/{p['slug']}/"
        urls.append(loc)
        rss_items.append(
            f"<item><title>{esc(p['title'])}</title><link>{esc(loc)}</link>"
            f"<description>{esc(p.get('meta_description', ''))}</description></item>"
        )

    sitemap = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"  <url><loc>{esc(u)}</loc></url>\n" for u in urls)
        + "</urlset>\n"
    )
    (DIST_DIR / "sitemap.xml").write_text(sitemap, encoding="utf-8")
    (DIST_DIR / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {base}/sitemap.xml\n", encoding="utf-8")
    rss = (
        '<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel>'
        f"<title>{esc(cfg['site_name'])}</title><link>{esc(base)}</link>"
        f"<description>{esc(cfg['site_tagline'])}</description>{''.join(rss_items)}</channel></rss>\n"
    )
    (DIST_DIR / "rss.xml").write_text(rss, encoding="utf-8")
    print(f"Built {len(pages)} pages into {DIST_DIR}")


if __name__ == "__main__":
    build()
