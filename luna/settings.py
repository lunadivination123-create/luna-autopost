"""設定・パスまわり。"""
from __future__ import annotations

import datetime as dt
import json
import os
from functools import lru_cache
from pathlib import Path

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
CONTENT_DIR = ROOT / "content"   # 投稿データ（post.json 等。Gitで管理）
SITE_DIR = ROOT / "site"         # 画像・動画・確認ページ（毎回作り直してGitHub Pagesに公開。Git管理外）
JST = dt.timezone(dt.timedelta(hours=9))

load_dotenv(ROOT / ".env")


@lru_cache(maxsize=1)
def brand() -> dict:
    with open(ROOT / "config" / "brand.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def site_link_text() -> str:
    """無料占いページへのリンク行（設定がなければ空文字）。"""
    sl = brand().get("site_link") or {}
    if not sl.get("url"):
        return ""
    return f"{(sl.get('label') or '').strip()}\n{sl['url']}".strip()


def ig_caption(body: str, hashtags: list[str]) -> str:
    """Instagram のキャプション = 本文 + 無料占いページのリンク + ハッシュタグ。"""
    sl = brand().get("site_link") or {}
    link = site_link_text() if sl.get("instagram", True) else ""
    tags = " ".join("#" + t for t in hashtags)
    return "\n\n".join(part for part in (body.strip(), link, tags) if part)


def threads_text(text: str, idx: int, max_chars: int = 500) -> str:
    """Threads の idx 本目（0=朝）。設定された本にだけリンクを足す。文字数を超えるときは足さない。"""
    sl = brand().get("site_link") or {}
    link = site_link_text()
    if not link or idx not in (sl.get("threads_posts") or []):
        return text
    out = f"{text.rstrip()}\n\n{link}"
    return out if len(out) <= max_chars else text


def env(name: str, default: str | None = None) -> str | None:
    value = os.environ.get(name)
    return value if value not in (None, "") else default


def today_jst() -> dt.date:
    return dt.datetime.now(JST).date()


def parse_date(value: str | None) -> dt.date:
    if not value or value == "today":
        return today_jst()
    if value == "tomorrow":
        return today_jst() + dt.timedelta(days=1)
    return dt.date.fromisoformat(value)


def post_dir(d: dt.date) -> Path:
    return CONTENT_DIR / d.isoformat()


def load_post(d: dt.date) -> dict | None:
    path = post_dir(d) / "post.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def save_post(d: dt.date, post: dict) -> Path:
    path = post_dir(d) / "post.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(post, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def public_url(d: dt.date, relpath: str) -> str:
    """GitHub Pages 等で公開された画像・動画のURL（Meta APIはURLから取得するため必須）。"""
    base = env("PUBLIC_BASE_URL")
    if not base:
        raise RuntimeError("PUBLIC_BASE_URL が未設定です（例: https://ユーザー名.github.io/リポジトリ名）")
    return f"{base.rstrip('/')}/{d.isoformat()}/{relpath}"


def approved_dates() -> set[str]:
    """approved.txt に書かれた日付（1行に1つ、例: 2026-12-16）。"""
    path = ROOT / "approved.txt"
    if not path.exists():
        return set()
    return {line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()}


def is_approved(d: dt.date) -> bool:
    """require_approval: true のとき、approved.txt に日付が書かれた日だけ公開する。"""
    if not brand().get("require_approval"):
        return True
    return d.isoformat() in approved_dates()
