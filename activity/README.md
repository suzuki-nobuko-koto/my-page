# 活動報告（SNS の投稿から作るページ）

## 仕組み

1. **収集**：GitHub Actions（`.github/workflows/collect-activity.yml`）が毎週月曜 6:00 に次の2つを順に実行します。
   - `scripts/fetch_x.py`：X API で @petit_tama3 の新しい投稿を取得（自分の投稿の読み取りは1件約0.001ドル）
   - `scripts/fetch_buffer.py`：Buffer API（無料）で Instagram・Threads・X の送信済み投稿を取得。
     同じ内容を複数の SNS に送った投稿は 1 件にまとめ、それぞれへのリンクを付けます

   X を X API で取るのは、Buffer が X の投稿を一部返さないことがあるためです（2026-12 に引用ポストで確認）。
   Secrets から `X_BEARER_TOKEN` を消すと X API は使わず費用ゼロになりますが、X の取りこぼしがありえます。
   その場合も、Buffer が写真を返さなかった投稿は `note` に書かれます。
   結果は `activity-draft` ブランチにコミットされ、main 向けのプルリクエストができます。
2. **選定**：各投稿の `status` を決め、必要ならタイトルを付けます（Claude が下書きします）。
3. **生成**：`python3 scripts/build_activity.py` で `activity/index.html` と、トップページの「最新の活動報告」を作り直します。
4. **公開**：プルリクエストを確認して main にマージすると、Cloudflare が自動で公開します。

工事中モードの間は、`/activity/` も工事中ページになります（`_redirects`）。

## Buffer API キーの登録（最初に1回）

1. https://publish.buffer.com/settings/api で API キーを作る（無料プランは1個まで）
2. GitHub のリポジトリ → Settings → Secrets and variables → Actions → New repository secret
   - Name: `BUFFER_API_KEY` / Secret: 作ったキー
3. Actions 画面の collect-activity →「Run workflow」で動作確認

無料プランの API 上限は 1 チャンネル 30 日で 1,000 回です。週1回の実行で使うのは数回です。


## 公開されるファイルについて（大事）

サイトはリポジトリのフォルダをそのまま Cloudflare に公開しています。公開したくないものは `.assetsignore` で除外しています。
- スクリプト・`.git`・`.github`・説明書き（`*.md`）・投稿データ（`activity/posts/`）・`activity/*.json`
- 掲載していない写真（非掲載・未確認の投稿の写真と、`hidden` の写真）… `build_activity.py` が毎回自動で書き出します

新しく公開したくない種類のファイルを置くときは、`.assetsignore` に追記してください。
なお GitHub のリポジトリ自体が公開（public）の場合、ここで除外したファイルも GitHub 上では見えます。

## ファイル

| パス | 内容 |
|---|---|
| `activity/posts/<日付>_<投稿ID>.json` | 投稿1件分のデータ |
| `img/activity/<年>/<月>/<投稿ID>-<番号>.jpg` | 写真（長辺1600px・位置情報などのEXIFは削除済み） |
| `activity/state.json` | 前回どこまで取得したか（X は `newest_id` より新しい投稿、Buffer は `buffer_newest_due` の3日前から取得し、取得済みのものは除く） |
| `activity/last-run.json` | 直近の実行結果（件数・エラー。X 分は `x` の中） |

## 投稿データの項目

```json
{
  "id": "2114918743256203317", // X に投稿があれば X の投稿ID、なければ Buffer の投稿ID
  "url": "https://x.com/petit_tama3/status/…",
  "links": [{ "service": "x", "url": "…" }, { "service": "instagram", "url": "…" }],  // SNS ごとの元の投稿
  "created_at": "2026-10-27T12:14:56+09:00",
  "kind": "post",            // post（通常） / quote（引用）
  "text": "本文（X の原文のまま）",
  "photos": [{ "src": "img/activity/…jpg", "width": 1600, "height": 1067, "alt": "" }],
  "videos": [{ "poster": "img/activity/…jpg", "width": 1280, "height": 720, "type": "video" }],
  "status": "pending",       // pending（未確認） / published（掲載） / hidden（掲載しない）
  "title": "",               // 空なら本文の1行目を使う
  "note": "",                // 選定のメモ（ページには出ない）
  "source": "buffer",        // Buffer から取得した投稿
  "buffer_ids": ["…"]        // まとめた Buffer の投稿ID（重複取得の防止）
}
```

記事を引用した投稿では、次の項目も使えます。

- `photos` の `"cover": true` … その画像を本文の上に表示する（自作の図解など）
- `"article": { "url", "title", "source", "date" }` … 本文の下に記事のリンクカードを出し、本文からその URL を省く。記事の写真は載せない
- `"youtube": "動画ID"` … 本文中のその動画の URL の下に、YouTube の再生画面を置く。写真がなければ、トップの一覧には動画のアイキャッチを出す
- `"embed_quote": true` … 引用リポストの引用元（`quoted_url`）を、X の公式の埋め込みでそのまま表示する。要約や書き換えはしない

SNS に投稿していない文章も、`activity/posts/<日付>_<ID>.json` を手で作れば載せられます（`"source": "manual"`、`links` は空）。

ページ上部のミニカレンダー（`js/activity-calendar.js`）は、載っている記事の日付から自動で作られます。記事を足すだけで印が付きます。

## 掲載の基準

- 載せる：写真付きの活動報告（街頭活動・議会傍聴・情報公開請求・調査など）
- 載せない：個人的な投稿、他の人への批判、真偽が確認できない内容
- 一般の方の顔がはっきり写っている写真は載せない（党員の方は事前に了解をもらう）
- 他の人が撮った写真は、撮影者の了解をもらってから載せる
- 選挙の告示前は「投票してください」にあたる表現を載せない（事前運動の禁止）
- 本文は原文のまま載せ、元の投稿へのリンクを付ける（載せたくない部分だけを省くことはある。その場合は note に書く）
- 予告だけの投稿や、中止になった活動（雨で朝のご挨拶をお休みした、など）は載せない。実際に行った活動の報告だけを載せる
- SNS で投稿を削除したときは、`status` を `hidden` にする
