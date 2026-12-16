"""コマンド一覧:  python -m luna <コマンド> --help

  sky            その日の天体情報を表示
  prepare        投稿を生成（Claude API）して content/日付/post.json に保存。APIキーがなければ何もしない
  brief          週1まとめ作成: 次の7日分のお題とルールを drafts/brief.md に書き出す
  save           週1まとめ作成: drafts/日付.json を検査して content/ に保存
  check         保存済みの投稿をNGワード・文字数チェック
  build-site     画像・動画・確認ページを site/ に作る
  publish        時間帯（morning / noon / evening）の投稿を各SNSへ公開
  whoami         Instagram / Threads の接続と投稿権限を確認し、ユーザーIDを .env に保存（投稿はしない）
  threads-login  Threadsにログインして長期トークン（60日）を .env に保存（認証ウィンドウ方式）
  threads-token  Threadsの短期トークンを長期トークン（60日）に交換して .env に保存（短期トークンが手元にある場合）
  refresh-tokens Instagram / Threads のトークンを更新（GitHubのSecretsも更新可）
  push-secrets   .env の値を GitHub の Secrets に登録（gh コマンドを使用）
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import subprocess
import sys
import time
import urllib.parse

import requests

from . import compliance
from .astro import sky_for
from .links import ig_caption, threads_plan
from .settings import JST, ROOT, approved_dates, brand, env, is_approved, load_post, parse_date, post_dir, public_url, save_post

SECRET_KEYS = [
    "ANTHROPIC_API_KEY", "PUBLIC_BASE_URL",
    "IG_USER_ID", "IG_ACCESS_TOKEN",
    "THREADS_USER_ID", "THREADS_ACCESS_TOKEN",
    "X_API_KEY", "X_API_SECRET", "X_ACCESS_TOKEN", "X_ACCESS_SECRET",
    "GH_SECRETS_PAT",  # トークン自動更新（refresh-tokens.yml）が Secrets を書き換えるために使う
]

# 時間帯ごとに何を出すか
SLOTS = {
    "morning": [("threads", 0), ("x", 0)],
    "noon": [("instagram_reel", None), ("threads", 1)],
    "evening": [("instagram", None), ("threads", 2), ("x", 1)],
}


# ---------------------------------------------------------------- helpers
def _set_env_value(key: str, value: str) -> None:
    path = ROOT / ".env"
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    out, done = [], False
    for line in lines:
        if line.split("=", 1)[0].strip() == key:
            out.append(f"{key}={value}")
            done = True
        else:
            out.append(line)
    if not done:
        out.append(f"{key}={value}")
    path.write_text("\n".join(out) + "\n", encoding="utf-8")
    os.environ[key] = value


def _published_path(d: dt.date):
    return post_dir(d) / "published.json"


def _load_published(d: dt.date) -> dict:
    p = _published_path(d)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def _save_published(d: dt.date, log: dict) -> None:
    p = _published_path(d)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8")


def _wait_until_public(urls: list[str], timeout: int = 420) -> None:
    """GitHub Pagesの反映待ち（Metaが画像を取りに来た時に404だと失敗するため）。"""
    start = time.time()
    pending = list(urls)
    while pending and time.time() - start < timeout:
        pending = [u for u in pending if requests.head(u, timeout=20, allow_redirects=True).status_code != 200]
        if pending:
            time.sleep(10)
    if pending:
        raise RuntimeError(f"公開URLにアクセスできません（{len(pending)}件）: {pending[0]}")


def _ig_caption(c: dict) -> str:
    return ig_caption(c["instagram_caption"], c["instagram_hashtags"])


def _reel_caption(c: dict) -> str:
    return ig_caption(c["tiktok_caption"], c["instagram_hashtags"])


# ---------------------------------------------------------------- commands
def cmd_sky(args) -> int:
    print(sky_for(parse_date(args.date)).as_prompt_text())
    return 0


def cmd_prepare(args) -> int:
    d = parse_date(args.date)
    existing = load_post(d)
    if not env("ANTHROPIC_API_KEY"):
        # 週1まとめ作成モード: 投稿文は Claude のプランで作って content/ に入れておく
        if existing:
            print(f"{d} の投稿はすでにあります（週1まとめ作成モード）")
        else:
            print(f"::warning::{d} の投稿がまだありません。Claudeに「来週分を作って」と頼んでください（APIキー未設定のため自動生成はしません）")
        return 0

    from .generator import generate_note_draft, generate_post

    if existing and not args.force:
        print(f"{d} の投稿はすでにあります（作り直すときは --force）")
    else:
        print(f"{d} の投稿を生成します…")
        post = generate_post(d)
        path = save_post(d, post)
        print(f"  → {path.relative_to(ROOT)}  状態: {post['status']}")
        for issue in post["issues"]:
            print(f"  ⚠ {issue}")

    # 月曜分を作るタイミング（日曜の夜）で、その週の note 下書きも作る
    if d.weekday() == 0:
        note_path = ROOT / "content" / "notes" / f"{d.isoformat()}.md"
        if not note_path.exists() or args.force:
            print(f"{d} 週の note 下書きを生成します…")
            note_path.parent.mkdir(parents=True, exist_ok=True)
            note_path.write_text(generate_note_draft(d), encoding="utf-8")
            print(f"  → {note_path.relative_to(ROOT)}")
    return 0


def cmd_brief(args) -> int:
    from .manual import DRAFTS_DIR, brief_text, next_start

    start = next_start() if args.start == "auto" else parse_date(args.start)
    DRAFTS_DIR.mkdir(exist_ok=True)
    out = DRAFTS_DIR / "brief.md"
    out.write_text(brief_text(start, args.days), encoding="utf-8")
    end = start + dt.timedelta(days=args.days - 1)
    print(f"{start}〜{end} のブリーフを {out.relative_to(ROOT)} に書き出しました")
    print(f"各日の下書きを drafts/<日付>.json に書いて、python -m luna save drafts/*.json を実行してください")
    return 0


def cmd_save(args) -> int:
    import glob
    from pathlib import Path

    from .manual import save_draft

    files = sorted({Path(f) for pattern in args.files for f in (glob.glob(pattern) or [pattern])})
    files = [f for f in files if f.suffix == ".json"]
    if not files:
        print("保存する .json ファイルがありません")
        return 1
    failed = 0
    for f in files:
        ok, problems = save_draft(f, force=args.force)
        if ok:
            print(f"✓ {f.stem}: 保存しました")
        else:
            failed += 1
            print(f"✗ {f.name}: 保存していません")
            for p in problems:
                print(f"    - {p}")
    print(f"保存 {len(files) - failed}件 / 要修正 {failed}件")
    return 1 if failed else 0


def cmd_check(args) -> int:
    d = parse_date(args.date)
    post = load_post(d)
    if not post:
        print(f"{d} の投稿がありません")
        return 1
    issues = compliance.check_post(post["content"], brand()["platforms"])
    print("問題なし" if not issues else "\n".join(f"⚠ {i}" for i in issues))
    return 0 if not issues else 1


def cmd_build_site(args) -> int:
    from .site import build_site

    base = parse_date(args.date)
    offsets = [int(x) for x in args.offsets.split(",")]
    dates = [base + dt.timedelta(days=o) for o in offsets]
    built = build_site(dates, with_video=not args.no_video)
    print("site/ を作成しました: " + ", ".join(d.isoformat() for d in built))
    return 0


def cmd_publish(args) -> int:
    d = parse_date(args.date)
    dry = args.dry_run
    platforms = brand()["platforms"]
    log = _load_published(d)
    failures = 0
    warned: set[str] = set()

    def say_once(msg: str) -> None:
        if msg not in warned:
            warned.add(msg)
            print(msg)

    def ready(day: dt.date) -> dict | None:
        post = load_post(day)
        if not post:
            say_once(f"  {day} の投稿がありません → スキップ")
            return None
        manually_ok = day.isoformat() in approved_dates()
        if post.get("status") != "ready" and not manually_ok:
            say_once(f"  {day} は自動チェックで問題が見つかっています（確認して approved.txt に日付を書くと公開されます）")
            return None
        if not is_approved(day):
            say_once(f"  {day} は未承認です（approved.txt に日付を書くと公開されます）")
            return None
        return post

    print(f"[{args.slot}] {d} の公開{'（dry-run）' if dry else ''}")
    for platform, idx in SLOTS[args.slot]:
        key = platform if idx is None else f"{platform}_{idx}"
        if key in log and not dry:
            print(f"  {key}: 公開済み → スキップ")
            continue
        try:
            if platform == "instagram":
                if not platforms["instagram"].get("enabled"):
                    continue
                post = ready(d)
                if not post:
                    continue
                c = post["content"]
                urls = [public_url(d, f"slides/{i + 1:02d}.jpg") for i in range(len(c["slides"]))]
                if not dry:
                    _wait_until_public(urls)
                pub = _instagram(dry)
                if not pub:
                    continue
                result = pub.carousel(urls, _ig_caption(c), c.get("alt_text"))

            elif platform == "instagram_reel":
                ig = platforms["instagram"]
                if not ig.get("enabled") or not ig.get("post_reel", True):
                    continue
                src = d - dt.timedelta(days=1)  # 前日のカルーセルをリールにして別の層に届ける
                post = ready(src)
                if not post:
                    continue
                url = public_url(src, "reel.mp4")
                if not dry:
                    _wait_until_public([url])
                pub = _instagram(dry)
                if not pub:
                    continue
                result = pub.reel(url, _reel_caption(post["content"]))

            elif platform == "threads":
                if not platforms["threads"].get("enabled"):
                    continue
                post = ready(d)
                if not post:
                    continue
                texts = post["content"]["threads_posts"]
                if idx >= len(texts):
                    continue
                pub = _threads(dry)
                if not pub:
                    continue
                item = threads_plan(post)[idx]
                tag = platforms["threads"].get("topic_tag")
                if item["images"]:
                    urls = [public_url(d, f"slides/{i + 1:02d}.jpg") for i in range(len(post["content"]["slides"]))]
                    if not dry:
                        _wait_until_public(urls)
                    result = pub.carousel(urls, item["text"], tag)
                else:
                    result = pub.text(item["text"], tag, link=item["link"])

            elif platform == "x":
                if not platforms["x"].get("enabled"):
                    continue
                post = ready(d)
                if not post:
                    continue
                texts = post["content"]["x_posts"]
                if idx >= len(texts):
                    continue
                pub = _x(dry)
                if not pub:
                    continue
                result = pub.post(texts[idx])
            else:
                continue

            print(f"  ✓ {key}: {result}")
            if not dry:
                log[key] = {"id": result, "at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}
                _save_published(d, log)
        except Exception as e:  # 1つ失敗しても他のSNSは続ける
            failures += 1
            print(f"  ✗ {key}: {e}")
    return 1 if failures else 0


def _instagram(dry: bool):
    from .publishers.instagram import InstagramPublisher

    uid, token = env("IG_USER_ID"), env("IG_ACCESS_TOKEN")
    if not (uid and token):
        if dry:
            return InstagramPublisher("IG_USER_ID", "", dry_run=True)
        print("  Instagram: IG_USER_ID / IG_ACCESS_TOKEN が未設定 → スキップ")
        return None
    return InstagramPublisher(uid, token, dry_run=dry)


def _threads(dry: bool):
    from .publishers.threads import ThreadsPublisher

    uid, token = env("THREADS_USER_ID"), env("THREADS_ACCESS_TOKEN")
    if not (uid and token):
        if dry:
            return ThreadsPublisher("THREADS_USER_ID", "", dry_run=True)
        print("  Threads: THREADS_USER_ID / THREADS_ACCESS_TOKEN が未設定 → スキップ")
        return None
    return ThreadsPublisher(uid, token, dry_run=dry)


def _x(dry: bool):
    from .publishers.x import XPublisher

    keys = [env(k) for k in ("X_API_KEY", "X_API_SECRET", "X_ACCESS_TOKEN", "X_ACCESS_SECRET")]
    if not all(keys):
        if dry:
            return XPublisher("k", "s", "t", "s", dry_run=True)
        print("  X: APIキーが未設定 → スキップ")
        return None
    return XPublisher(*keys, dry_run=dry)


def cmd_whoami(args) -> int:
    from .publishers import PublishError, instagram, threads

    failures = 0
    if env("IG_ACCESS_TOKEN"):
        try:
            info = instagram.whoami(env("IG_ACCESS_TOKEN"))
            print(f"Instagram: @{info.get('username')}  user_id={info.get('user_id')}")
            if info.get("user_id"):
                _set_env_value("IG_USER_ID", str(info["user_id"]))
                print("  → .env の IG_USER_ID に保存しました")
                if len(info.get("all") or []) > 1:
                    print(f"  （このトークンで使えるアカウント: {', '.join(info['all'])}）")
                q = instagram.InstagramPublisher(str(info["user_id"]), env("IG_ACCESS_TOKEN")).quota()
                usage = (q.get("data") or [{}])[0].get("quota_usage", "?")
                print(f"  投稿の権限: OK（直近24時間の投稿数 {usage}）")
                if instagram.is_unified(env("IG_ACCESS_TOKEN")):
                    print(f"  方式: 統合ログイン / トークンの期限: {_expiry_text(instagram.token_expiry(env('IG_ACCESS_TOKEN')))}")
        except PublishError as e:
            failures += 1
            print(f"Instagram: {e}")
    else:
        print("Instagram: .env に IG_ACCESS_TOKEN がありません")
    if env("THREADS_ACCESS_TOKEN"):
        try:
            info = threads.whoami(env("THREADS_ACCESS_TOKEN"))
            print(f"Threads: @{info.get('username')}  id={info.get('id')}")
            _set_env_value("THREADS_USER_ID", str(info["id"]))
            print("  → .env の THREADS_USER_ID に保存しました")
            q = threads.quota(str(info["id"]), env("THREADS_ACCESS_TOKEN"))
            usage = (q.get("data") or [{}])[0].get("quota_usage", "?")
            print(f"  投稿の権限: OK（直近24時間の投稿数 {usage}）")
        except PublishError as e:
            failures += 1
            print(f"Threads: {e}")
    else:
        print("Threads: .env に THREADS_ACCESS_TOKEN がありません（python -m luna threads-login で取得）")
    return 1 if failures else 0


def _expiry_text(ts: int | None) -> str:
    if ts is None:
        return "確認できませんでした"
    if ts == 0:
        return "なし（更新不要）"
    return dt.datetime.fromtimestamp(ts, JST).strftime("%Y-%m-%d まで")


def _threads_redirect_uri() -> str | None:
    base = env("PUBLIC_BASE_URL")
    return base.rstrip("/") + "/" if base else None


def _extract_auth_code(raw: str) -> str:
    """戻り先URLをまるごと貼っても、コードだけ貼っても受け付ける（末尾の #_ は外す）。"""
    raw = raw.strip().strip('"').strip("'")
    if "code=" in raw:
        query = urllib.parse.urlsplit(raw).query if "://" in raw else raw.split("?", 1)[-1]
        found = urllib.parse.parse_qs(query).get("code")
        raw = found[0] if found else raw.split("code=", 1)[1]
    return raw.split("#", 1)[0].strip()


def cmd_threads_login(args) -> int:
    from .publishers import PublishError, threads

    app_id, secret, redirect = env("THREADS_APP_ID"), env("THREADS_APP_SECRET"), _threads_redirect_uri()
    missing = [k for k, v in (("THREADS_APP_ID", app_id), ("THREADS_APP_SECRET", secret), ("PUBLIC_BASE_URL", redirect)) if not v]
    if missing:
        print(".env に " + "・".join(missing) + " を書いてから実行してください")
        return 1
    raw = env("THREADS_AUTH_CODE")
    if not raw:
        print("1. Metaアプリの Threads の設定で「有効なOAuthリダイレクトURI」に、次のURLを登録して保存:")
        print(f"   {redirect}")
        print("2. 次のURLをブラウザで開き、Lunaのアカウントで「許可」を押す:")
        print(f"   {threads.authorize_url(app_id, redirect)}")
        print("3. 移動した先（投稿キットのページ）のアドレスをまるごとコピーし、.env の THREADS_AUTH_CODE= のあとに貼って保存")
        print("4. もう一度 python -m luna threads-login を実行（コードの有効期限は1時間・1回限り）")
        return 0
    code = _extract_auth_code(raw)
    _set_env_value("THREADS_AUTH_CODE", "")  # 1回限りのコードなので、成否にかかわらず消す
    try:
        short = threads.exchange_code(app_id, secret, code, redirect)["access_token"]
        data = threads.exchange_long_lived(short, secret)
        token = data["access_token"]
        _set_env_value("THREADS_ACCESS_TOKEN", token)
        info = threads.whoami(token)
    except PublishError as e:
        print(f"うまくいきませんでした: {e}")
        print("コードは1時間・1回限りです。手順2からやり直してください（python -m luna threads-login で案内が出ます）")
        return 1
    _set_env_value("THREADS_USER_ID", str(info["id"]))
    days = int(data.get("expires_in", 0)) // 86400
    print(f"Threads: @{info.get('username')} と接続しました（トークンは .env に保存。有効 {days} 日、以後は毎週自動更新）")
    return 0


def cmd_threads_token(args) -> int:
    from .publishers import threads

    short, secret = env("THREADS_SHORT_TOKEN"), env("THREADS_APP_SECRET")
    if not (short and secret):
        print(".env に THREADS_SHORT_TOKEN と THREADS_APP_SECRET を書いてから実行してください")
        return 1
    data = threads.exchange_long_lived(short, secret)
    _set_env_value("THREADS_ACCESS_TOKEN", data["access_token"])
    print(f"長期トークンを .env の THREADS_ACCESS_TOKEN に保存しました（有効 {int(data.get('expires_in', 0)) // 86400} 日）")
    return 0


def _gh_secret_set(name: str, value: str, repo: str | None) -> None:
    cmd = ["gh", "secret", "set", name]
    if repo:
        cmd += ["--repo", repo]
    subprocess.run(cmd, input=value, text=True, check=True, capture_output=True)


def cmd_refresh_tokens(args) -> int:
    from .publishers import instagram, threads

    repo = env("GITHUB_REPOSITORY")
    failures = 0
    for name, fn in (("IG_ACCESS_TOKEN", instagram.refresh_token), ("THREADS_ACCESS_TOKEN", threads.refresh_token)):
        token = env(name)
        if not token:
            continue
        try:
            data = fn(token)
            if data is None:  # 統合ログインのトークン（Instagram）
                from .publishers import instagram

                ts = instagram.token_expiry(token)
                print(f"{name}: 統合ログインのトークン。期限: {_expiry_text(ts)}")
                if ts and ts - time.time() < 14 * 86400:
                    failures += 1
                    print(f"{name}: 期限が近いので、Metaのアプリ画面で「トークンを生成」し直して登録してください")
                continue
            new = data["access_token"]
            days = int(data.get("expires_in", 0)) // 86400
            if args.update_github:
                _gh_secret_set(name, new, repo)
                print(f"{name}: 更新しました（あと{days}日有効）→ GitHub Secrets も更新")
            else:
                _set_env_value(name, new)
                print(f"{name}: 更新しました（あと{days}日有効）→ .env を更新")
        except Exception as e:
            failures += 1
            print(f"{name}: 更新に失敗 {e}")
    return 1 if failures else 0


def cmd_push_secrets(args) -> int:
    n = 0
    for key in SECRET_KEYS:
        value = env(key)
        if value:
            _gh_secret_set(key, value, args.repo)
            print(f"  ✓ {key}")
            n += 1
    print(f"{n}件を GitHub Secrets に登録しました")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="luna", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("sky"); p.add_argument("--date"); p.set_defaults(fn=cmd_sky)
    p = sub.add_parser("prepare"); p.add_argument("--date", default="tomorrow"); p.add_argument("--force", action="store_true"); p.set_defaults(fn=cmd_prepare)
    p = sub.add_parser("brief"); p.add_argument("--start", default="auto"); p.add_argument("--days", type=int, default=7); p.set_defaults(fn=cmd_brief)
    p = sub.add_parser("save"); p.add_argument("files", nargs="+"); p.add_argument("--force", action="store_true"); p.set_defaults(fn=cmd_save)
    p = sub.add_parser("check"); p.add_argument("--date", default="tomorrow"); p.set_defaults(fn=cmd_check)
    p = sub.add_parser("build-site"); p.add_argument("--date", default="today"); p.add_argument("--offsets", default="-1,0,1"); p.add_argument("--no-video", action="store_true"); p.set_defaults(fn=cmd_build_site)
    p = sub.add_parser("publish"); p.add_argument("--slot", required=True, choices=list(SLOTS)); p.add_argument("--date", default="today"); p.add_argument("--dry-run", action="store_true"); p.set_defaults(fn=cmd_publish)
    p = sub.add_parser("whoami"); p.set_defaults(fn=cmd_whoami)
    p = sub.add_parser("threads-login"); p.set_defaults(fn=cmd_threads_login)
    p = sub.add_parser("threads-token"); p.set_defaults(fn=cmd_threads_token)
    p = sub.add_parser("refresh-tokens"); p.add_argument("--update-github", action="store_true"); p.set_defaults(fn=cmd_refresh_tokens)
    p = sub.add_parser("push-secrets"); p.add_argument("--repo", help="例: yourname/luna-autopost"); p.set_defaults(fn=cmd_push_secrets)

    args = parser.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
