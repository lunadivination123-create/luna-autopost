"""APIを使わない「週1まとめ作成」モード。

Claudeのプラン（Claude Code など）で投稿文を書き、ここで検査して保存する。
  1. python -m luna brief           → drafts/brief.md に、書くためのルールと各日のお題を書き出す
  2. drafts/YYYY-MM-DD.json を書く  → 形式は brief.md のとおり
  3. python -m luna save drafts/*.json → 形式とNG表現を検査し、問題がなければ content/ に保存
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

from . import compliance
from .astro import sky_for
from .generator import POST_SCHEMA, WEEKDAYS, _system_prompt, _user_prompt
from .settings import CONTENT_DIR, ROOT, brand, load_post, save_post, today_jst

DRAFTS_DIR = ROOT / "drafts"
MODEL_LABEL = "claude-plan（週1まとめ作成）"


def next_start() -> dt.date:
    """いちばん先の日付の投稿の翌日（なければ明日）。"""
    tomorrow = today_jst() + dt.timedelta(days=1)
    latest = None
    for p in CONTENT_DIR.glob("*/post.json"):
        try:
            d = dt.date.fromisoformat(p.parent.name)
        except ValueError:
            continue
        latest = d if latest is None or d > latest else latest
    if latest is None or latest < tomorrow:
        return tomorrow
    return latest + dt.timedelta(days=1)


def _skeleton() -> str:
    example = {
        "title": "表紙の見出しと同じでよい",
        "slides": [
            {"heading": "表紙の見出し（18字以内）", "body": "表紙のサブタイトル（30字以内）", "palm_line": "none"},
            {"heading": "見出し（18字以内）", "body": "本文（120字以内。手相の図を入れる枚は70字以内）", "palm_line": "none"},
        ],
        "instagram_caption": "300〜700字",
        "instagram_hashtags": ["#なしの単語", "5個以内"],
        "alt_text": "画像の説明（100字程度）",
        "threads_posts": ["朝", "昼", "夜"],
        "x_posts": ["朝（120字以内・URLなし）", "夜"],
        "tiktok_caption": "80〜200字",
        "tiktok_hashtags": ["4〜6個"],
    }
    return json.dumps(example, ensure_ascii=False, indent=2)


def brief_text(start: dt.date, days: int) -> str:
    parts = [
        f"# 週1まとめ作成ブリーフ（{start.isoformat()} から {days}日分）",
        "",
        "各日について `drafts/<日付>.json` を1つずつ書き、`python -m luna save drafts/*.json` で検査・保存する。",
        "JSONのキーは下の見本と同じものだけを使う（余計なキーは不可）。palm_line は none / life / head / heart / fate / marriage / sun のどれか。",
        "",
        "## JSONの形",
        "```json",
        _skeleton(),
        "```",
        "",
        "## 書くときのルール（APIで生成するときと同じ指示）",
        _system_prompt(),
        "",
        "## 各日のお題",
    ]
    for i in range(days):
        d = start + dt.timedelta(days=i)
        exists = " ※すでに投稿あり（作り直す場合だけ書く）" if load_post(d) else ""
        prompt, _ = _user_prompt(d)
        parts += ["", f"### {d.isoformat()}（{WEEKDAYS[d.weekday()]}） → drafts/{d.isoformat()}.json{exists}", "", prompt.strip()]
    return "\n".join(parts) + "\n"


def schema_errors(content: object) -> list[str]:
    """POST_SCHEMA との食い違いを返す（jsonschemaを入れずに済むよう、必要な分だけ手で確認）。"""
    errs: list[str] = []
    if not isinstance(content, dict):
        return ["JSONの一番外側がオブジェクト（{...}）ではありません"]
    props = POST_SCHEMA["properties"]
    for key in POST_SCHEMA["required"]:
        if key not in content:
            errs.append(f"「{key}」がありません")
    for key in content:
        if key not in props:
            errs.append(f"「{key}」は使えないキーです")
    for key in ("title", "instagram_caption", "alt_text", "tiktok_caption"):
        if key in content and not isinstance(content[key], str):
            errs.append(f"「{key}」は文字列にしてください")
    for key in ("instagram_hashtags", "threads_posts", "x_posts", "tiktok_hashtags"):
        v = content.get(key)
        if key in content and not (isinstance(v, list) and all(isinstance(x, str) for x in v)):
            errs.append(f"「{key}」は文字列の配列にしてください")
    slides = content.get("slides")
    if not isinstance(slides, list):
        errs.append("「slides」は配列にしてください")
        return errs
    item = props["slides"]["items"]
    allowed = item["properties"]["palm_line"]["enum"]
    for i, s in enumerate(slides, 1):
        if not isinstance(s, dict):
            errs.append(f"スライド{i}がオブジェクトではありません")
            continue
        for key in item["required"]:
            if key not in s:
                errs.append(f"スライド{i}に「{key}」がありません")
        for key in s:
            if key not in item["properties"]:
                errs.append(f"スライド{i}の「{key}」は使えないキーです")
        if s.get("palm_line", "none") not in allowed:
            errs.append(f"スライド{i}の palm_line「{s.get('palm_line')}」は使えません（{' / '.join(allowed)}）")
    return errs


def save_draft(path: Path, force: bool = False) -> tuple[bool, list[str]]:
    """drafts/YYYY-MM-DD.json を検査して保存する。戻り値は（保存したか, 問題のリスト）。"""
    try:
        d = dt.date.fromisoformat(path.stem)
    except ValueError:
        return False, [f"ファイル名を「日付.json」（例 2026-12-16.json）にしてください: {path.name}"]
    try:
        content = json.loads(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as e:
        return False, [f"JSONとして読めません: {e}"]

    errs = schema_errors(content)
    if errs:
        return False, errs
    content["instagram_hashtags"] = [t.lstrip("#") for t in content["instagram_hashtags"]]
    content["tiktok_hashtags"] = [t.lstrip("#") for t in content["tiktok_hashtags"]]

    issues = compliance.check_post(content, brand()["platforms"])
    if issues:
        return False, issues
    if load_post(d) and not force:
        return False, [f"{d} の投稿はすでにあります（置き換えるときは --force）"]

    sky = sky_for(d)
    _, theme = _user_prompt(d)
    save_post(d, {
        "date": d.isoformat(),
        "theme": theme,
        "sky": sky.as_prompt_text(),
        "content": content,
        "issues": [],
        "status": "ready",
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "model": MODEL_LABEL,
    })
    return True, []
