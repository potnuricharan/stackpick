import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import build as build_mod  # noqa: E402
import generate as gen_mod  # noqa: E402


def test_extract_json():
    raw = '```json\n{"a": 1}\n```'
    assert gen_mod.extract_json(raw) == {"a": 1}


def test_render_and_build(tmp_path, monkeypatch):
    pages_file = tmp_path / "pages.json"
    pages_file.write_text(
        json.dumps([
            {
                "slug": "a-vs-b",
                "title": "A vs B",
                "category": "Test",
                "a": "A",
                "b": "B",
                "published_at": "2026-12-20",
                "meta_description": "Test desc",
                "summary": "Summary",
                "comparison_rows": [{"feature": "Price", "a": "Free", "b": "$10"}],
                "pros_a": ["Fast"],
                "cons_a": ["None"],
                "pros_b": ["Rich"],
                "cons_b": ["Paid"],
                "verdict": "Use A.",
                "faqs": [{"q": "Q1?", "a": "A1"}],
            }
        ]),
        encoding="utf-8",
    )
    dist_dir = tmp_path / "dist"
    monkeypatch.setattr(build_mod, "PAGES_PATH", pages_file)
    monkeypatch.setattr(build_mod, "DIST_DIR", dist_dir)
    build_mod.build()

    assert (dist_dir / "index.html").exists()
    assert (dist_dir / "a-vs-b" / "index.html").exists()
    assert (dist_dir / "sitemap.xml").exists()
    assert (dist_dir / "robots.txt").exists()
    assert (dist_dir / "rss.xml").exists()
    assert "FAQPage" in (dist_dir / "a-vs-b" / "index.html").read_text(encoding="utf-8")


if __name__ == "__main__":
    import tempfile
    test_extract_json()
    with tempfile.TemporaryDirectory() as td:
        class MP:
            def setattr(self, obj, name, val):
                setattr(obj, name, val)
        test_render_and_build(Path(td), MP())
    print("All tests passed.")
