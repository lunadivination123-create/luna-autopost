"""無料占いページ（web/uranai/）の文章を、投稿と同じNG表現チェックにかける。

    python tools/check_uranai.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from luna.compliance import find_ng  # noqa: E402

PAGE = ROOT / "web" / "uranai"


def main() -> int:
    bad = 0
    for name in ("index.html", "texts.js", "articles.js"):
        text = (PAGE / name).read_text(encoding="utf-8")
        text = re.sub(r"<style>.*?</style>", "", text, flags=re.S)
        text = re.sub(r"<[^>]+>", " ", text)
        text = re.sub(r"https?://\S+", " ", text)
        ng = find_ng(text)
        print(f"{name}: {'OK' if not ng else ng}")
        bad += len(ng)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
