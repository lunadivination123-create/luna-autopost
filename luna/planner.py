"""その日のテーマを決める。"""
from __future__ import annotations

import datetime as dt
import json

from .astro import SkyInfo
from .settings import CONTENT_DIR, brand


def resolve(entry: dict | list, d: dt.date) -> dict:
    """曜日に複数テーマが並んでいる場合は、週ごとに交互に使う。"""
    if isinstance(entry, list):
        return dict(entry[d.isocalendar().week % len(entry)])
    return dict(entry)


def theme_for(d: dt.date, sky: SkyInfo) -> dict:
    b = brand()
    if sky.is_new_moon_day:
        return dict(b["special_days"]["new_moon"], format="表紙＋星座テーマ＋願いの書き方＋例文＋まとめ")
    if sky.is_full_moon_day:
        return dict(b["special_days"]["full_moon"], format="表紙＋星座テーマ＋手放しワーク＋まとめ")
    return resolve(b["weekly_themes"][d.weekday()], d)


def recent_titles(theme_key: str, before: dt.date, limit: int = 12) -> list[str]:
    """同じテーマの過去タイトル（ネタかぶり防止用）。"""
    titles: list[str] = []
    if not CONTENT_DIR.exists():
        return titles
    for path in sorted(CONTENT_DIR.glob("*/post.json"), reverse=True):
        try:
            day = dt.date.fromisoformat(path.parent.name)
        except ValueError:
            continue
        if day >= before:
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("theme", {}).get("key") == theme_key:
            titles.append(data["content"]["title"])
        if len(titles) >= limit:
            break
    return titles
