"""Instagram のフィード・リール投稿（公式API。Facebookページ不要）。

2つのトークンに対応する:
- 統合ログイン（Unified Login。2026年以降の新しいアプリはこちら）
  トークンは「EAA…」で始まる。graph.facebook.com を使い、/me ではなく
  /me/assigned_instagram_accounts でInstagramアカウントIDを調べる。
- Instagramログイン（それ以前に作ったアプリ）。トークンは「IG…」で始まる。graph.instagram.com を使う。
どちらかは IG_LOGIN=unified / instagram で明示もできる。

流れ: メディアコンテナ作成 → 処理完了を待つ → media_publish（どちらも同じ）
画像はJPEG、公開URLに置く必要がある（PUBLIC_BASE_URL）。
"""
from __future__ import annotations

import time

import requests

from ..settings import env
from . import PublishError, raise_for_api

GRAPH = "https://graph.instagram.com"
GRAPH_FB = "https://graph.facebook.com"
FB_VERSION = "v27.0"


def is_unified(token: str | None) -> bool:
    mode = (env("IG_LOGIN") or "").lower()
    if mode in ("unified", "instagram"):
        return mode == "unified"
    return not (token or "").startswith("IG")


def _base(token: str | None = None) -> str:
    ver = env("IG_API_VERSION")
    if is_unified(token if token is not None else env("IG_ACCESS_TOKEN")):
        return f"{GRAPH_FB}/{ver or FB_VERSION}"
    return f"{GRAPH}/{ver}" if ver else GRAPH


class InstagramPublisher:
    def __init__(self, user_id: str, token: str, dry_run: bool = False):
        self.user_id = user_id
        self.token = token
        self.dry_run = dry_run

    def _post(self, path: str, data: dict, where: str) -> dict:
        resp = requests.post(f"{_base(self.token)}/{path}", data={**data, "access_token": self.token}, timeout=60)
        return raise_for_api(resp, where)

    def _get(self, path: str, params: dict, where: str) -> dict:
        resp = requests.get(f"{_base(self.token)}/{path}", params={**params, "access_token": self.token}, timeout=60)
        return raise_for_api(resp, where)

    def _wait(self, container_id: str, timeout: int = 600) -> None:
        start = time.time()
        while time.time() - start < timeout:
            data = self._get(container_id, {"fields": "status_code,status"}, "Instagram 処理状況の確認")
            code = data.get("status_code")
            if code in ("FINISHED", "PUBLISHED"):
                return
            if code in ("ERROR", "EXPIRED"):
                raise PublishError(f"Instagram コンテナ {container_id} が {code}: {data.get('status')}")
            time.sleep(5)
        raise PublishError(f"Instagram コンテナ {container_id} の処理が{timeout}秒で終わりませんでした")

    def quota(self) -> dict:
        return self._get(f"{self.user_id}/content_publishing_limit", {"fields": "quota_usage,config"}, "投稿上限の確認")

    def carousel(self, image_urls: list[str], caption: str, alt_text: str | None = None) -> str:
        if self.dry_run:
            print(f"    [dry-run] Instagram カルーセル {len(image_urls)}枚 / キャプション{len(caption)}字")
            for u in image_urls:
                print(f"      - {u}")
            return "dry-run"
        children = []
        for i, url in enumerate(image_urls):
            data = {"image_url": url, "is_carousel_item": "true"}
            if alt_text and i == 0:
                data["alt_text"] = alt_text
            try:
                child = self._post(f"{self.user_id}/media", data, f"Instagram 画像{i + 1}の登録")
            except PublishError:
                if "alt_text" not in data:
                    raise
                data.pop("alt_text")  # alt_text 非対応のAPIバージョンだった場合は外して再試行
                child = self._post(f"{self.user_id}/media", data, f"Instagram 画像{i + 1}の登録")
            children.append(child["id"])
        for cid in children:
            self._wait(cid)
        parent = self._post(
            f"{self.user_id}/media",
            {"media_type": "CAROUSEL", "children": ",".join(children), "caption": caption},
            "Instagram カルーセルの作成",
        )
        self._wait(parent["id"])
        published = self._post(f"{self.user_id}/media_publish", {"creation_id": parent["id"]}, "Instagram 公開")
        return published["id"]

    def reel(self, video_url: str, caption: str, share_to_feed: bool = True) -> str:
        if self.dry_run:
            print(f"    [dry-run] Instagram リール {video_url} / キャプション{len(caption)}字")
            return "dry-run"
        container = self._post(
            f"{self.user_id}/media",
            {
                "media_type": "REELS",
                "video_url": video_url,
                "caption": caption,
                "share_to_feed": "true" if share_to_feed else "false",
            },
            "Instagram リールの登録",
        )
        self._wait(container["id"], timeout=900)
        published = self._post(f"{self.user_id}/media_publish", {"creation_id": container["id"]}, "Instagram リール公開")
        return published["id"]


def _wanted_username() -> str:
    from ..settings import brand

    return (brand().get("brand", {}).get("handles", {}).get("instagram") or "").lstrip("@")


def whoami(token: str) -> dict:
    """{"user_id", "username"} を返す（投稿先のInstagramアカウント）。"""
    if not is_unified(token):
        resp = requests.get(f"{_base(token)}/me", params={"fields": "user_id,username", "access_token": token}, timeout=30)
        return raise_for_api(resp, "Instagram アカウント確認")
    resp = requests.get(
        f"{_base(token)}/me/assigned_instagram_accounts",
        params={"fields": "id,username", "access_token": token},
        timeout=30,
    )
    accounts = raise_for_api(resp, "Instagram アカウント確認").get("data") or []
    if not accounts:
        raise PublishError("このトークンで使えるInstagramアカウントがありません（トークン生成のときに @luna28403 を選んだか確認）")
    want = _wanted_username()
    acc = next((a for a in accounts if a.get("username") == want), accounts[0])
    return {"user_id": acc["id"], "username": acc.get("username"), "all": [a.get("username") for a in accounts]}


def token_expiry(token: str) -> int | None:
    """統合ログインのトークンの有効期限（UNIX秒。0は期限なし）。調べられなければ None。"""
    try:
        resp = requests.get(
            f"{_base(token)}/debug_token", params={"input_token": token, "access_token": token}, timeout=30
        )
        data = raise_for_api(resp, "トークン確認").get("data", {})
        return int(data.get("expires_at", 0))
    except Exception:
        return None


def refresh_token(token: str) -> dict | None:
    """Instagramログインのトークンを60日延長する。統合ログインのトークンはここでは更新しない（None）。"""
    if is_unified(token):
        return None
    resp = requests.get(
        f"{GRAPH}/refresh_access_token",
        params={"grant_type": "ig_refresh_token", "access_token": token},
        timeout=30,
    )
    return raise_for_api(resp, "Instagram トークン更新")
