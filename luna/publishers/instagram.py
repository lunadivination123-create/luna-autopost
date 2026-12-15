"""Instagram API with Instagram Login（Facebookページ不要）でのフィード・リール投稿。

流れ: メディアコンテナ作成 → 処理完了を待つ → media_publish
画像はJPEG、公開URLに置く必要がある（PUBLIC_BASE_URL）。
"""
from __future__ import annotations

import time

import requests

from ..settings import env
from . import PublishError, raise_for_api

GRAPH = "https://graph.instagram.com"


def _base() -> str:
    ver = env("IG_API_VERSION")
    return f"{GRAPH}/{ver}" if ver else GRAPH


class InstagramPublisher:
    def __init__(self, user_id: str, token: str, dry_run: bool = False):
        self.user_id = user_id
        self.token = token
        self.dry_run = dry_run

    def _post(self, path: str, data: dict, where: str) -> dict:
        resp = requests.post(f"{_base()}/{path}", data={**data, "access_token": self.token}, timeout=60)
        return raise_for_api(resp, where)

    def _get(self, path: str, params: dict, where: str) -> dict:
        resp = requests.get(f"{_base()}/{path}", params={**params, "access_token": self.token}, timeout=60)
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


def whoami(token: str) -> dict:
    resp = requests.get(f"{_base()}/me", params={"fields": "user_id,username", "access_token": token}, timeout=30)
    return raise_for_api(resp, "Instagram アカウント確認")


def refresh_token(token: str) -> dict:
    resp = requests.get(
        f"{GRAPH}/refresh_access_token",
        params={"grant_type": "ig_refresh_token", "access_token": token},
        timeout=30,
    )
    return raise_for_api(resp, "Instagram トークン更新")
