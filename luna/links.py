"""投稿に足すリンクと画像（無料占いページ・note記事・スライド画像）。

投稿文そのもの（content/<日付>/post.json）にはURLを書かない。公開するときに、ここで決めた形で足す。
設定は config/brand.yaml の site_link / note_link / platforms.threads.image_posts。
note記事の一覧は web/uranai/articles.js（無料占いページと共用）。
"""
from __future__ import annotations

import json
import re

from .settings import ROOT, brand

ARTICLES_JS = ROOT / "web" / "uranai" / "articles.js"


def note_articles() -> list[dict]:
    """公開済み（url のある）note記事の一覧。"""
    if not ARTICLES_JS.exists():
        return []
    m = re.search(r"window\.LUNA_ARTICLES\s*=\s*(\[.*\])\s*;?\s*$", ARTICLES_JS.read_text(encoding="utf-8"), re.S)
    if not m:
        return []
    return [a for a in json.loads(m.group(1)) if a.get("url")]


def _site_link() -> tuple[str, str] | None:
    sl = brand().get("site_link") or {}
    if not sl.get("url"):
        return None
    return (sl.get("label") or "").strip(), sl["url"]


def _score(article: dict, text: str) -> int:
    return sum(text.count(k) for k in article.get("keywords") or [] if k)


def pick_article(post: dict, idx: int) -> dict | None:
    """idx 本目の投稿（とその日のテーマ）にいちばん話題が合うnote記事。合うものがなければ None。
    ほかの本は見ない（夜の「返信で教えてね」などで、関係ない記事が選ばれてしまうため）。"""
    posts = post["content"]["threads_posts"]
    main = posts[idx] if idx < len(posts) else ""
    rest = (post.get("theme") or {}).get("title", "")
    best, best_score = None, 0
    for a in note_articles():
        s = 2 * _score(a, main) + _score(a, rest)
        if s > best_score:
            best, best_score = a, s
    return best


def _note_link(post: dict, idx: int) -> tuple[str, str] | None:
    nl = brand().get("note_link") or {}
    a = pick_article(post, idx)
    if a:
        label = nl.get("paid_label" if a.get("paid") else "label") or ""
        return label.strip(), a["url"]
    if nl.get("profile_url"):
        return (nl.get("profile_label") or "").strip(), nl["profile_url"]
    return None


def threads_plan(post: dict) -> list[dict]:
    """その日のThreads各本の {text, link, images}。link があればリンクの画像カード、images ならスライド画像を付ける。"""
    b = brand()
    th = b["platforms"]["threads"]
    max_chars = th.get("max_chars", 500)
    site_posts = (b.get("site_link") or {}).get("threads_posts") or []
    note_posts = (b.get("note_link") or {}).get("threads_posts") or []
    image_posts = th.get("image_posts") or []
    plan = []
    for i, text in enumerate(post["content"]["threads_posts"]):
        link = None
        if i in note_posts:
            link = _note_link(post, i)
        elif i in site_posts:
            link = _site_link()
        item = {"text": text, "link": None, "images": i in image_posts}
        if link:
            out = f"{text.rstrip()}\n\n" + "\n".join(x for x in link if x)
            if len(out) <= max_chars:
                item.update(text=out, link=link[1])
        plan.append(item)
    return plan


def ig_caption(body: str, hashtags: list[str]) -> str:
    """Instagram のキャプション = 本文 + 無料占いページのリンク + ハッシュタグ。"""
    sl = brand().get("site_link") or {}
    link = _site_link() if sl.get("instagram", True) else None
    link_text = "\n".join(x for x in link if x) if link else ""
    tags = " ".join("#" + t for t in hashtags)
    return "\n\n".join(part for part in (body.strip(), link_text, tags) if part)
