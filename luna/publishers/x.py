"""X API v2 でのテキスト投稿（OAuth 1.0a ユーザーコンテキスト）。

2026年時点のX APIは従量課金: 投稿1件 約$0.015、URL入りは約$0.20。
→ 本文にURLを入れない（compliance.py でもチェック）。
"""
from __future__ import annotations

from requests_oauthlib import OAuth1Session

from . import raise_for_api

ENDPOINT = "https://api.x.com/2/tweets"


class XPublisher:
    def __init__(self, api_key: str, api_secret: str, access_token: str, access_secret: str, dry_run: bool = False):
        self.dry_run = dry_run
        self.session = OAuth1Session(
            api_key, client_secret=api_secret, resource_owner_key=access_token, resource_owner_secret=access_secret
        )

    def post(self, text: str) -> str:
        if self.dry_run:
            print(f"    [dry-run] X {len(text)}字: {text[:40]}…")
            return "dry-run"
        resp = self.session.post(ENDPOINT, json={"text": text}, timeout=30)
        data = raise_for_api(resp, "X 投稿")
        return data["data"]["id"]
