"""公開用サイト（GitHub Pages）を作る。

役割は4つ:
1. Instagram / Threads が画像・動画を取りに来る公開URL
2. 投稿前の確認ページ（承認モードのとき）
3. TikTok用キット（スマホで開いて動画を保存→キャプションをコピー→TikTokに投稿）
4. 無料占いページ（web/ をそのまま公開。web/uranai/ → …/luna-autopost/uranai/）
"""
from __future__ import annotations

import datetime as dt
import html
import shutil

from .render import render_post
from .links import ig_caption, threads_plan
from .settings import CONTENT_DIR, SITE_DIR, brand, is_approved, load_post
from .video import make_reel

WEEKDAYS = "月火水木金土日"


def build_site(dates: list[dt.date], with_video: bool = True) -> list[dt.date]:
    if SITE_DIR.exists():
        shutil.rmtree(SITE_DIR)
    SITE_DIR.mkdir(parents=True)
    web = SITE_DIR.parent / "web"  # 手書きの公開ページ（無料占いなど）
    if web.exists():
        shutil.copytree(web, SITE_DIR, dirs_exist_ok=True)
    built: list[dt.date] = []
    for d in dates:
        post = load_post(d)
        if not post:
            continue
        out = SITE_DIR / d.isoformat()
        result = render_post(post, out)
        if with_video:
            make_reel(result["frames"], out / "reel.mp4")
        shutil.rmtree(out / "reel_frames", ignore_errors=True)
        built.append(d)

    notes = sorted((CONTENT_DIR / "notes").glob("*.md"), reverse=True)[:2] if (CONTENT_DIR / "notes").exists() else []
    (SITE_DIR / ".nojekyll").write_text("", encoding="utf-8")
    (SITE_DIR / "robots.txt").write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
    (SITE_DIR / "index.html").write_text(_index_html(built, notes), encoding="utf-8")
    return built


def _e(text: str) -> str:
    return html.escape(text or "")


def _copy_block(label: str, text: str) -> str:
    return (
        f'<div class="copy"><div class="copy-head"><span>{_e(label)}</span>'
        f'<button onclick="copyText(this)">コピー</button></div><pre>{_e(text)}</pre></div>'
    )


def _card(d: dt.date) -> str:
    post = load_post(d)
    c = post["content"]
    status = post.get("status")
    approved = is_approved(d)
    badge = "公開OK" if status == "ready" and approved else ("要確認" if status != "ready" else "承認待ち")
    issues = "".join(f"<li>{_e(i)}</li>" for i in post.get("issues", []))
    slides = "".join(
        f'<img src="{d.isoformat()}/slides/{i + 1:02d}.jpg" loading="lazy" alt="slide {i + 1}">'
        for i in range(len(c["slides"]))
    )
    tt_tags = " ".join("#" + t for t in c["tiktok_hashtags"])
    threads = "".join(
        _copy_block(f"Threads {['朝', '昼', '夜'][i] if i < 3 else i + 1}{'（＋スライド画像）' if p['images'] else ''}", p["text"])
        for i, p in enumerate(threads_plan(post))
    )
    xs = "".join(_copy_block(f"X {['朝', '夜'][i] if i < 2 else i + 1}", t) for i, t in enumerate(c["x_posts"]))
    video = (
        f'<video src="{d.isoformat()}/reel.mp4" poster="{d.isoformat()}/slides/01.jpg" controls playsinline preload="none"></video>'
        f'<a class="btn" href="{d.isoformat()}/reel.mp4" download="luna-{d.isoformat()}.mp4">動画を保存（TikTok用）</a>'
    )
    return f"""
<section class="card">
  <h2>{d.month}/{d.day}（{WEEKDAYS[d.weekday()]}）<span class="badge">{badge}</span></h2>
  <p class="theme">{_e(post['theme']['title'])}｜<b>{_e(c['title'])}</b></p>
  {'<ul class="issues">' + issues + '</ul>' if issues else ''}
  <div class="slides">{slides}</div>
  <h3>TikTok キット</h3>
  {video}
  {_copy_block('TikTok キャプション', c['tiktok_caption'] + chr(10) + chr(10) + tt_tags)}
  <details><summary>Instagram キャプション</summary>{_copy_block('Instagram', ig_caption(c['instagram_caption'], c['instagram_hashtags']))}</details>
  <details><summary>Threads / X</summary>{threads}{xs}</details>
</section>"""


def _index_html(dates: list[dt.date], notes) -> str:
    b = brand()["brand"]
    cards = "".join(_card(d) for d in sorted(dates, reverse=True)) or "<p>まだ投稿がありません。</p>"
    note_links = "".join(
        f"<details><summary>{n.stem} 週の note 下書き</summary>{_copy_block('note本文（Markdown）', n.read_text(encoding='utf-8'))}</details>"
        for n in notes
    )
    return f"""<!DOCTYPE html>
<html lang="ja"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>{_e(b['short_name'])} 投稿キット</title>
<style>
  body {{ margin:0; font-family: system-ui, "Hiragino Sans", "Noto Sans JP", sans-serif; background:#16133a; color:#f6f0e6; }}
  header {{ padding:20px 16px 4px; }} h1 {{ font-size:20px; margin:0; color:#e9c880; }}
  main {{ padding:8px 12px 40px; max-width:720px; margin:auto; }}
  .card {{ background:#241e52; border-radius:16px; padding:16px; margin:14px 0; }}
  h2 {{ font-size:18px; margin:0 0 6px; }} h3 {{ font-size:15px; color:#e9c880; margin:18px 0 8px; }}
  .badge {{ font-size:12px; background:#e9c880; color:#16133a; border-radius:99px; padding:2px 10px; margin-left:8px; }}
  .theme {{ font-size:14px; color:#cdbef2; margin:0 0 10px; }}
  .issues {{ background:#5a2340; border-radius:10px; padding:10px 10px 10px 28px; font-size:13px; }}
  .slides {{ display:flex; gap:8px; overflow-x:auto; scroll-snap-type:x mandatory; }}
  .slides img {{ width:70%; max-width:300px; border-radius:10px; scroll-snap-align:start; }}
  video {{ width:60%; max-width:260px; border-radius:12px; display:block; margin-bottom:8px; }}
  .btn {{ display:inline-block; background:#e9c880; color:#16133a; padding:10px 16px; border-radius:10px; text-decoration:none; font-weight:bold; }}
  .copy {{ background:#1b1745; border-radius:10px; margin:10px 0; }}
  .copy-head {{ display:flex; justify-content:space-between; align-items:center; padding:8px 10px 0; font-size:13px; color:#cdbef2; }}
  .copy button {{ background:#cdbef2; border:0; border-radius:8px; padding:6px 12px; font-weight:bold; }}
  pre {{ white-space:pre-wrap; word-break:break-word; margin:0; padding:8px 10px 12px; font-family:inherit; font-size:14px; line-height:1.6; }}
  details summary {{ cursor:pointer; margin:12px 0 4px; color:#cdbef2; }}
  a {{ color:#e9c880; }}
</style></head>
<body>
<header><h1>{_e(b['name'])} 投稿キット</h1></header>
<main>
{cards}
{('<section class="card"><h2>note 下書き</h2>' + note_links + '</section>') if note_links else ''}
</main>
<script>
function copyText(btn) {{
  const text = btn.closest('.copy').querySelector('pre').innerText;
  navigator.clipboard.writeText(text).then(() => {{ btn.textContent = 'コピーしました'; setTimeout(() => btn.textContent = 'コピー', 1500); }});
}}
</script>
</body></html>"""
