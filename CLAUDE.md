# Luna 自動投稿 — Claude向けメモ

占い師「Luna」のSNS自動投稿の仕組み。投稿文は**APIを使わず、週1回Claudeのプランでまとめて作る**運用（`ANTHROPIC_API_KEY` は未設定）。
画像・動画づくりと各SNSへの投稿は GitHub Actions（`.github/workflows/daily.yml`）が毎日自動で行う。

## 「来週分を作って」と頼まれたら
1. `git pull --rebase`（Actions が毎日 `content/` に記録をコミットしているため、必ず最初に取り込む）
2. `python -m luna brief` → `drafts/brief.md` に次の7日分のお題とルールが出る。**全部読んでから書く。**
   - 開始日は「いちばん先の投稿の翌日」に自動で決まる。日付を指定するときは `--start 2026-12-21`
3. 各日について `drafts/<日付>.json` を書く。形・文字数・NG表現・口調はすべて `brief.md` のとおり。
   - 天体の話は、その日の「天体情報」に書かれていることだけを使う
   - 手相の回（木曜）は、線を見せたいスライドに `palm_line` を入れる。それ以外は `"none"`
   - 同じ週の中で、切り口や書き出しが重ならないようにする
4. `python -m luna save drafts/*.json` → 形式とNG表現を検査し、問題のない日だけ `content/<日付>/post.json` に保存される。
   ✗ が出た日は指摘どおり直して、もう一度 `save`。全部 ✓ になるまで繰り返す。
5. 見た目を確認する（任意）: `python -m luna build-site --date <初日> --offsets=0,1,2,3,4,5,6 --no-video` → `site/<日付>/slides/*.jpg`
6. `git add content` → コミット → `git push`
7. ユーザーに伝える: 投稿キット https://lunadivination123-create.github.io/luna-autopost/ で確認できること（Actionsの次回実行後に反映。すぐ見たいときは Actions で Luna daily を手動実行）。

## 承認（`require_approval: true` の間）
- ユーザーが「OK」と言った日付だけ、`approved.txt` に1行ずつ（例 `2026-12-16`）書いてコミット・プッシュする。
- ユーザーの明確なOKなしに日付を足さない。

## やってはいけないこと
- `.env`・`docs/`（計画書・出品文案）をコミットしない（`.gitignore` 済み）
- リポジトリ変数 `LUNA_SCHEDULE` を、ユーザーの明確な指示なしに `on` にしない（定時投稿が始まるため）
- 鑑定・ココナラの案内を投稿に入れない（`config/brand.yaml` の `offer_readings: false` の間）
- 自動いいね・自動フォロー・DMの自動化、非公式APIは使わない

## 主なファイル
- `config/brand.yaml` … 口調・ペルソナ・曜日テーマ・各SNSの設定
- `luna/generator.py` … 書くときのルール（`_system_prompt`）。`brief` もここから作られる
- `luna/compliance.py` … NG表現と文字数のチェック
- `luna/manual.py` … 週1まとめ作成（`brief` / `save`）
