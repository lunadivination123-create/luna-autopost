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

## note 記事を作るとき（手動投稿・A8リンク入り）
1. ラッコキーワードで狙うKWを決め、上位記事の見出しを抽出（`headline` の frequentHeadlines）。タイトルと大見出し・小見出しにKWを入れ、上位記事が扱う論点はすべてカバーする。
2. 下書きは `drafts/note/NN_タイトル.txt`（gitignore 済み）。書式は `tools/note_html.py` の冒頭コメントのとおり。本文1行目は必ず「※この記事にはアフィリエイト広告（PR）を含みます。」
3. 本文を `luna.compliance.find_ng` で検査（体験談の捏造・効果の断定・不安をあおる表現は書かない）。
4. 画像は `python tools/note_art.py drafts/note/NN_images.json`（1記事5〜6枚＋リンク用ボタン）。広告主のバナーやLP画像は使わない。
5. `python tools/note_html.py drafts/note/NN_*.txt <Downloads/Luna_note/記事フォルダ>` でコピペ用ページを作り、ユーザーに渡す。note への公開はユーザーが行う。
6. Amazon（Luna用トラッキングID `luna.divination123-22`）は、下書きに `[文字（PR）](amazon:検索キーワード)` または `(amazon:ASIN)` と書くと `note_html.py` がリンクにし、アソシエイト表記も自動で入る。商品画像は使わない。Amazon のサイトは Claude のブラウザから開けない。
   - 商品を選ぶときは `python tools/amazon_items.py search "キーワード" --rating 4` を先に試す（Creators API、認証情報は .env）。使えれば返ってきた URL をそのまま貼る。`AssociateNotEligible`（直近30日の売上10件未満）なら検索結果リンク `(amazon:キーワード)` にする。
7. **どの記事にも** Amazon リンクを2〜3本と、テーマに合う A8 の提携中案件を入れる（医療・相談窓口が中心の記事は除く）。案件とリンクは `Downloads/Luna_note/A8_noteリンク一覧.txt`、記事ごとの割り当ては `記事計画_KW.csv` の「A8案件」「Amazon」列。ボタン画像は `drafts/note/buttons*.json` → `Downloads/Luna_note/buttons/`。
   - 出会い系（イククル・ワクワクメール・ミントC!J・デジカフェ・ASOBO）: リンクの近くに「18歳未満の方は利用できません」。援助・割り切り・パパ活・「完全無料」「サクラなし」は書かない。
   - 探偵（探偵の窓口・原一・ALG）: 「不倫」の語は使わない（NG）。不安をあおらない。原一だけに誘導する形にしない。

## 無料占いページ（web/uranai/ → https://lunadivination123-create.github.io/luna-autopost/uranai/）
- `build-site` が `web/` を丸ごと `site/` にコピーして公開する（Actions の次回実行で反映）。
- 文章は `web/uranai/texts.js`（すべてオリジナル。他の占い師の文章は使わない）。変えたら `python tools/check_uranai.py` でNG検査。
- note記事の一覧は `web/uranai/articles.js`（ページとThreadsの自動投稿で共用）。記事を公開したら1件足し、`url` と `keywords`（Threadsでその記事を選ぶ言葉）を入れる。JSONとして読むので書式を崩さない。広告リンク・鑑定の案内はこのページに入れない。
- 月のデータ `web/uranai/moon.js` は 2028-12-31 まで。切れる前に `python tools/moon_data.py 2026-12-01 2030-12-31` で作り直す。
- SNS投稿へのリンクと画像は投稿時に自動で足す（`luna/links.py`、設定は `config/brand.yaml` の `site_link`・`note_link`・`platforms.threads.image_posts`）。投稿文（`drafts/*.json`）にはURLを書かない。
  - Instagram: カルーセル・リールのキャプションに無料占いページのURL
  - Threads: 朝＝無料占いページ（リンクカード）、昼＝話題に合うnote記事（合わなければnoteトップ）、夜＝その日のスライド画像
