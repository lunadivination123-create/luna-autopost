/* note記事の一覧。無料占いページ（texts.js）と、Threadsの自動投稿（luna/links.py）の両方が読む。
 * 記事を公開したら、ここに1件足す（url が null の記事は、どちらにも出ない）。
 * 下の [ … ] は JSON として読むので、キーも文字列も "…" で囲み、最後の要素のあとにカンマを付けないこと。
 * - tags     : "love" = タロットの結果に出す / "year" = 星座占いの結果に出す
 * - keywords : Threadsの昼の投稿（とその日のテーマ）にこの言葉があれば、この記事のリンクを付ける。空なら付けない
 * - paid     : 有料記事なら true（「有料記事」と明記して案内する）
 */
window.LUNA_ARTICLES = [
  {"title": "復縁したい人へ｜復縁する方法6ステップと別れ方別の進め方・LINE例文", "tag": "復縁", "tags": ["love"], "url": "https://note.com/lunadivination/n/nf42c74727288", "keywords": ["復縁したい", "復縁する方法", "復縁の進め方", "復縁のステップ", "復縁の可能性", "復縁", "やり直"]},
  {"title": "元彼が忘れられないのはなぜ？未練と執着の違いと7つの整理法", "tag": "失恋", "tags": ["love"], "url": "https://note.com/lunadivination/n/n2571890262bc", "keywords": ["忘れられない", "元彼を忘れ", "未練", "執着"]},
  {"title": "彼氏と別れる夢の意味は？正夢になる？【夢占い】", "tag": "夢占い", "tags": ["love"], "url": "https://note.com/lunadivination/n/n72d24be00a52", "keywords": ["別れる夢", "振られる夢", "喧嘩する夢", "けんかする夢", "正夢", "逆夢"]},
  {"title": "復縁ロードマップ【セルフ版】｜別れ方6タイプ別の進め方と例文集", "tag": "復縁・有料note", "tags": ["love"], "paid": true, "url": "https://note.com/lunadivination/n/n2b17ba36013d", "keywords": ["ロードマップ", "最初の一通", "別れ方", "手放す", "動きどき"]},
  {"title": "彼氏を作る方法｜出会い占いで見る2027年の出会い運と出会いの場所", "tag": "出会い", "tags": ["love", "year"], "url": "https://note.com/lunadivination/n/n38f7cd8844a2", "keywords": ["彼氏が欲しい", "彼氏を作", "彼氏ができ", "出会い", "恋活", "出会い運"]},
  {"title": "元彼が夢に出てくる意味は？夢占いでわかる今の気持ちと復縁のサイン", "tag": "夢占い", "tags": ["love"], "url": "https://note.com/lunadivination/n/na473ffd72df3", "keywords": ["元彼の夢", "元カレの夢", "元彼が夢", "元カレが夢", "昔の恋人の夢"]},
  {"title": "好きな人が夢に出てくるのはなぜ？夢占いでわかるシーン別の意味", "tag": "夢占い", "tags": ["love"], "url": "https://note.com/lunadivination/n/nbf3f87a060ed", "keywords": ["夢に", "夢を見", "夢で", "夢占い", "片思い"]},
  {"title": "既読無視する男性心理とは？脈あり・脈なしサインと対処法", "tag": "既読無視", "tags": ["love"], "url": "https://note.com/lunadivination/n/n73890e87d51b", "keywords": ["既読無視", "既読スルー", "既読がつい", "既読のまま", "未読無視", "脈なし", "脈あり"]},
  {"title": "彼氏から連絡がこない…何日待つ？ほっとく期間の目安とNG行動", "tag": "連絡が来ない", "tags": ["love"], "url": "https://note.com/lunadivination/n/n6872eaf82474", "keywords": ["連絡", "返信", "既読", "未読", "LINE"]},
  {"title": "復縁の冷却期間はどのくらい？ケース別の目安と過ごし方", "tag": "復縁", "tags": ["love"], "url": "https://note.com/lunadivination/n/nb881e2ebf177", "keywords": ["復縁", "元彼", "元カレ", "元恋人", "別れ", "冷却期間", "やり直"]},
  {"title": "マッチングアプリに疲れた…婚活疲れの原因と休み方", "tag": "婚活疲れ", "tags": ["love"], "url": "https://note.com/lunadivination/n/ndc3c35461bcb", "keywords": ["婚活", "マッチングアプリ", "結婚相談所", "出会いがない"]},
  {"title": "誕生石一覧【1月〜12月・全29石】意味と石言葉", "tag": "誕生石", "tags": [], "url": "https://note.com/lunadivination/n/n89a89eb63d99", "keywords": ["誕生石", "パワーストーン", "天然石", "石言葉"]},
  {"title": "2027年の運勢｜星座×血液型で占う（12星座・4血液型・48タイプ）", "tag": "2027年・有料note", "tags": ["year"], "paid": true, "url": null, "keywords": ["2027", "来年", "年末", "新しい年", "血液型"]},
  {"title": "忘れられない元彼と再会した私が、復縁の星読みになるまで", "tag": "Lunaについて", "tags": [], "url": "https://note.com/lunadivination/n/n62cdf018574f", "keywords": []}
];
