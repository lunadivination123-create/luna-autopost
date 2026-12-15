# Luna🌙 占いSNS 自動投稿システム

占い師「Luna🌙星と心の癒し手」の Instagram・Threads・X・TikTok・note の発信を自動化し、フォロワーを増やすための仕組みです。

- 投稿の口調・曜日テーマ → [config/brand.yaml](config/brand.yaml)（ここを編集すると投稿内容が変わります）
- 計画書と出品文案は公開しないファイルなので、GitHubには置いていません（作業用パソコンの `docs/` にだけあります）。

---

## 投稿文の作り方（今の運用：API代0円）

- **週1回、Claude Code に「来週分を作って」と頼みます。** Claudeのプラン内で7日分の投稿文（カルーセル・キャプション・Threads 3本・X 2本・TikTokキャプション）をまとめて作り、検査してからGitHubに上げます。
- 手順の詳細は [CLAUDE.md](CLAUDE.md) にあります（Claude Code が自動で読みます）。
- `ANTHROPIC_API_KEY` を設定すると、毎晩21:30に翌日分を自動で作る方式にも切り替えられます（従量課金。下の「2.」）。

## 何が自動で動くか

| 時刻（日本時間） | 処理 |
|---|---|
| 21:30 | 翌日分の投稿文があるか確認する（APIキーがあるときだけ、なければ自動で作る） |
| 07:30 | Threads（朝） |
| 12:15 | 前日のカルーセルを縦動画にした**リール**、Threads（昼） |
| 20:30 | **Instagramカルーセル**、Threads（夜） |
| 毎週月曜 | Instagram・Threadsのトークンを自動更新（60日で切れるため） |

- **X・TikTok・note は手動で投稿します**（XはAPIが有料、TikTok・noteは公式APIの制約のため）。
  - 「投稿キット」ページ（GitHub Pages）をスマホで開きます。
  - **TikTok：動画を保存 → TikTokアプリで投稿 → キャプションをコピーして貼り付け**。約30秒です。
  - **X：投稿文をコピーしてXアプリに貼り付け**。約10秒です。
  - TikTokでは、アプリ内で流行りの音源を付けると伸びやすくなります。

### 安全装置
- **定時実行のスイッチ**
  - リポジトリ変数 `LUNA_SCHEDULE` を `on` にするまで、定時の自動実行は動きません。
  - 止めたいときは `off` にします（手動のテスト実行はいつでもできます）。
- **天体情報（新月・満月・逆行・星座移動）は実際に計算しています。** AIが存在しない天文イベントを書くことはありません。
- **NG表現の自動チェック**
  - 対象：断定、不安をあおる表現、縁切り・不倫、霊視、医療・投資、ココナラ外への誘導、XでのURL
  - 引っかかった場合は自動で書き直します。直らない場合は公開しません。
- **承認モード**（初期設定はON）
  - `approved.txt` に日付を書いた日だけ公開します。
  - 慣れたら `config/brand.yaml` の `require_approval: false` で完全自動にできます。
- **自動いいね・自動フォロー・DMボットは入れていません**（各SNSの規約違反になるため）。

---

## セットアップ（初回だけ。所要 2〜3時間）

> 画面の名前やボタンの位置は、各サービスの更新で変わることがあります。

### 0. 事前準備（スマホでOK）
1. **Instagramをプロアカウントにする**：設定 → アカウントの種類とツール → プロアカウントに切り替える → クリエイター
2. 売るものが決まるまでは、プロフィールのリンクをTikTokやThreadsにしておく。

### 1. GitHub にこのフォルダを置く
1. https://github.com で**Luna専用の**アカウントを作る（無料）。公開リポジトリにはアカウント名が表示されるため。
2. [GitHub CLI](https://cli.github.com/) を入れて、`gh auth login` で**Luna専用アカウント**にログインする。
3. このフォルダで次を実行し、公開リポジトリ `luna-autopost` を作ってアップロードする。
   - `.env` と `docs/` の計画書は**アップロードされません**（`.gitignore` で除外済み）。

```powershell
gh repo create luna-autopost --public --source . --push
```

4. GitHub Pages を「GitHub Actions」から公開する設定にする（画面なら **Settings → Pages → Source → GitHub Actions**）。

```powershell
gh api -X POST repos/{owner}/luna-autopost/pages -f build_type=workflow
```

5. 公開URLは `https://<ユーザー名>.github.io/luna-autopost` になります。これが `PUBLIC_BASE_URL` です。

### 2. Claude API キー（任意・今は使っていません）
今は週1回 Claude Code でまとめて作る運用なので、この手順は不要です。毎晩自動で作る方式にしたくなったときだけ行います。
1. https://console.anthropic.com でアカウントを作る。
2. 支払い方法を登録し、**API Keys** でキーを作る。
3. 目安の費用は月500〜1,000円です。

### 3. Meta（Instagram・Threads）の開発者アプリ
自分のアカウントにだけ投稿する使い方なので、**アプリ審査は不要**です（開発モードのままでOK）。

**事前に**：Instagram `@luna28403` を**プロアカウント（クリエイター）**にしておく（Instagramアプリ → 設定 → アカウントの種類とツール）。

1. https://developers.facebook.com に Facebook アカウントでログインし、開発者登録をする。
2. 「マイアプリ → アプリを作成」で Instagram 用のアプリを作る（アプリ名は例 `Luna Autopost`。「Insta」「Threads」などの商標は名前に入れられません）。
3. **Instagram の設定**（2026年以降の新しいアプリは「統合ログイン」方式）
   1. ユースケース「Instagramでメッセージとコンテンツを管理」→「カスタマイズ」→「**API setup with Unified login**」を開く。
   2. 「1. アプリを設定する」で設定（Instagramログイン対応）が「選択済み」になっていることを確認する。リダイレクトURLを求められたら `PUBLIC_BASE_URL` の末尾に `/` を付けたURLを登録する。
   3. 「**アクセストークンを生成**」→「アカウントを追加」で `@luna28403` を **Instagramテスター**として招待する。
   4. ブラウザ版Instagramの「設定 → ウェブサイトのアクセス許可 → アプリとウェブサイト → テスターへの招待」で承認する。
   5. 表に `@luna28403` が出たら「**トークンを生成**」→ ログインして許可 → 出てきたトークンを `.env` の `IG_ACCESS_TOKEN` に貼る（**一度しか表示されません**）。
   - 統合ログインのトークンは「EAA…」で始まり、graph.facebook.com 経由で投稿します（自動で判別）。期限は `whoami` で表示されます。
   - 古いアプリの「InstagramログインによるAPI設定」で作ったトークン（「IG…」で始まる）もそのまま使えます。
4. **Threads の設定**
   1. ユースケース「**Threads APIにアクセス**」でアプリを作る（Instagramと同じアプリに追加できない場合は、Threads用にもう1つ作る）。
   2. 権限 `threads_content_publish` を「追加」する（`threads_basic` は最初から入っています）。
   3. 「設定」で **ThreadsアプリID** と **Threads app secret** を `.env` の `THREADS_APP_ID` / `THREADS_APP_SECRET` に貼る。
   4. 同じ画面の「有効なOAuthリダイレクトURI」に `PUBLIC_BASE_URL` の末尾に `/` を付けたURLを登録して保存する（例 `https://ユーザー名.github.io/luna-autopost/`）。
   5. 「アプリの役割 → 役割 → メンバーを追加」で `luna28403` を **Threadsテスター**に追加し、Threads（ブラウザ版）の「設定 → アカウント → ウェブサイトのアクセス許可 → 招待」で承認する。
   6. トークンは下の「5.」の `threads-login` で取得します。

### 4. X（任意・今は自動投稿オフ）
今は `config/brand.yaml` で `x: enabled: false` にしてあり、投稿キットからコピーして手動で投稿します。自動にしたいときだけ以下を行い、`enabled: true` に戻します。
1. https://developer.x.com で開発者登録し、Appを作る。
2. **User authentication settings** の権限を **Read and write** にする。
3. その**あとで** Access Token / Secret を発行する。順番を逆にすると、読み取り専用のトークンになってしまいます。
4. X APIは従量課金です（1投稿 約$0.015）。クレジットを購入しておきます（1日2投稿で月150円程度）。
5. 不要なら、`config/brand.yaml` の `x: enabled: false` にします。

### 5. 手元のパソコンで設定ファイルを作ってテスト
PowerShellで、このフォルダを開いて実行します。

```powershell
python -m venv .venv
```
```powershell
.\.venv\Scripts\pip install -r requirements.txt
```
```powershell
Copy-Item .env.example .env
```

1. `.env` をメモ帳で開き、ここまでのキーやトークンを入れて保存する。
2. 次のコマンドを順に実行する。

```powershell
.\.venv\Scripts\python -m luna whoami
```
```powershell
.\.venv\Scripts\python -m luna threads-login
```

- `whoami`：Instagramにつながるか・投稿の権限があるかを確かめ、ユーザーIDを `.env` に保存する（投稿はしません）
- `threads-login`：1回目はThreadsの許可ページのURLが出る。許可したあと移動した先のアドレスを `.env` の `THREADS_AUTH_CODE` に貼って、もう一度実行すると、60日有効のトークンが `.env` に保存される

### 6. GitHub に秘密情報を登録する
1. トークンの毎週自動更新用に **Fine-grained personal access token** を作る。
   - 作成場所：GitHub → Settings → Developer settings → Personal access tokens → Fine-grained tokens
   - 対象：このリポジトリだけ（Only select repositories → luna-autopost）
   - 権限：Repository permissions の **Secrets: Read and write**
   - 作ったトークンを `.env` の `GH_SECRETS_PAT` に貼る。
2. 次を実行する（`.env` の中身が GitHub の Secrets に暗号化して登録されます。値は表示されません）。

```powershell
.\.venv\Scripts\python -m luna push-secrets --repo <ユーザー名>/luna-autopost
```

### 7. 動作確認（実際には投稿されない）
1. リポジトリの **Actions → Luna daily → Run workflow** を開く。
2. 次の順で実行する。
   1. `prepare` を実行する。
   2. `evening` を **dry_run にチェックを入れたまま**実行する。
3. ログに `[dry-run] Instagram カルーセル 7枚` などと出れば成功です。
4. 投稿キットページ（`PUBLIC_BASE_URL`）をスマホで開き、表示を確認する。

5. 問題なければ、定時実行のスイッチを入れる。翌日から時刻どおりに自動で動きます。

```powershell
gh variable set LUNA_SCHEDULE --body on --repo <ユーザー名>/luna-autopost
```

---

## 毎日・毎週の運用

| いつ | やること | 時間 |
|---|---|---|
| 毎週1回 | Claude Code に「来週分を作って」と頼み、投稿キットで7日分を確認する | 10分 |
| 承認モードの間 | 確認してOKな日を Claude に伝える（`approved.txt` に日付が入る） | 1分 |
| 毎日 | TikTok：投稿キットから動画を保存して投稿する | 1分 |
| 毎日 | X：投稿キットから朝・夜の投稿文をコピーして投稿する | 1分 |
| 毎日 | コメント・DMへの返信と、同じジャンルのアカウントとの交流（手動） | 15分 |
| 毎週（任意） | note：書きたい週は Claude Code に「今週のnoteも書いて」と頼み、確認・加筆して公開する（APIなしの運用では自動の下書きは作られません） | 20分 |
| 毎週日曜 | Instagramインサイトで「保存数・フォロー数」が多かった投稿をメモし、`brand.yaml` の曜日テーマを調整する | 15分 |

**内容を直したいとき**
- GitHubで `content/日付/post.json` を直接編集してOKです。画像は投稿の直前に作り直されます。
- 気に入らない日は、Claude Code に「12/20を作り直して」のように頼んでください。

---

## よくあるトラブル

| 症状 | 対処 |
|---|---|
| `code=190` / Invalid OAuth access token | トークンが失効しています。セットアップ3の手順でトークンを発行し直し、`push-secrets` で登録し直す |
| `公開URLにアクセスできません` | Settings → Pages の Source が「GitHub Actions」になっているか、`PUBLIC_BASE_URL` が正しいかを確認する |
| `自動チェックで問題が見つかっています` | 投稿キットで内容を確認する。問題なければ `approved.txt` に日付を書くと公開される |
| X が `402` / `403` | クレジット残高がないか、トークンが読み取り専用。権限を Read and write にしてからトークンを発行し直す |
| Actions が止まった | 公開リポジトリは60日間更新がないと定時実行が止まります（毎日コミットされるので通常は止まりません）。Actions画面で有効化する |

---

## ファイル構成

```
config/brand.yaml        口調・ペルソナ・曜日テーマ・各SNSの設定
luna/astro.py            天体計算（新月・満月・逆行・星座）
luna/generator.py        Claudeで投稿文とnote下書きを生成
luna/compliance.py       NG表現・文字数チェック
luna/render.py           カルーセル画像（1080x1350 JPEG）
luna/video.py            縦動画（1080x1920 MP4）
luna/site.py             投稿キットページ（GitHub Pages）
luna/publishers/         Instagram / Threads / X への投稿
content/日付/post.json   生成された投稿（公開ログ published.json も同じ場所）
content/notes/           note 下書き
docs/                    ロードマップ・ココナラ文案（非公開。GitHubには上げない）
samples/                 デザイン見本
```
