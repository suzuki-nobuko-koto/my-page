#!/usr/bin/env python3
"""Buffer の送信済み投稿を取得して、活動報告の下書きデータを作る。

GitHub Actions から週1回実行する想定（.github/workflows/collect-activity.yml）。
以前は X API（従量課金）から取得していたが、Buffer API（無料プランでも利用可）に切り替えた。

- X・Instagram・Threads の送信済み投稿を取得する。Buffer から送った投稿のほか、
  X アプリなどで直接投稿したもの（Buffer が取り込んだもの）も含まれる
- 同じ内容を3つの SNS に送った投稿は 1 件にまとめ、それぞれの SNS へのリンクを付ける
- 写真はダウンロードして長辺1600pxに縮小し、EXIF（位置情報など）を消して保存
- 投稿1件につき activity/posts/<日付>_<ID>.json を作る（status は "pending"）
  ID は X に投稿されていれば X の投稿ID、なければ Buffer の投稿ID
- すでにあるファイルは status などを変えない（別の SNS のリンクが増えたときだけ追記）
- 実行結果を activity/last-run.json に残す

必要な環境変数:
  BUFFER_API_KEY   … Buffer の API キー（GitHub の Secrets に登録）
                     https://publish.buffer.com/settings/api で作成
任意:
  BUFFER_ORG_ID    … Buffer の組織ID（既定は My organization）
  BUFFER_SINCE     … この日時以降に送信された投稿を取得する（初回のみ使用）
  BUFFER_DRY_RUN=1 … 取得だけしてファイルは書かない（件数とまとめ方を表示）
  X_BEARER_TOKEN   … Buffer が写真や全文を返さなかった X の投稿だけ、X API で取り直す
                     （1件約0.001ドル）。未設定なら note に書くだけ
ワークフローでは先に fetch_x.py（X API）を実行し、X の投稿はそちらで漏れなく取る。
Buffer は X の投稿を一部返さないことがある（引用ポストなどで確認）。
"""
from __future__ import annotations

import datetime as dt
import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
POSTS_DIR = ROOT / "activity" / "posts"
STATE_FILE = ROOT / "activity" / "state.json"
LAST_RUN = ROOT / "activity" / "last-run.json"
IMG_DIR = ROOT / "img" / "activity"

API = "https://api.buffer.com"
ORG_ID = os.environ.get("BUFFER_ORG_ID", "6b103047da4e27b96f7cf4de")
X_USERNAME = "petit_tama3"
# X API での最後の取得（2026-11-30 07:28 の投稿）の直後から
DEFAULT_SINCE = os.environ.get("BUFFER_SINCE", "2026-11-30T07:28:13+09:00")
OVERLAP = dt.timedelta(days=3)     # 前回の取得と少し重ねて、取りこぼしを防ぐ（重複は ID で除く）
GROUP_WINDOW = dt.timedelta(hours=2)   # 同じ本文でこの時間内なら同じ投稿とみなす
MAX_PAGES = 20             # 1回の実行で最大 1,000 件まで（暴走防止）
PHOTO_MAX = 1600           # 写真の長辺(px)
JST = dt.timezone(dt.timedelta(hours=9))
DRY = os.environ.get("BUFFER_DRY_RUN") == "1"

SERVICE_ORDER = {"twitter": 0, "instagram": 1, "threads": 2}
SERVICE_KEY = {"twitter": "x", "instagram": "instagram", "threads": "threads"}
X_STATUS_RE = re.compile(r"/status/(\d+)")
URL_RE = re.compile(r"https?://\S+")
# X で直接投稿したものは、写真・動画用の t.co が本文の最後に付く（途中のリンクは残す）
TRAILING_TCO_RE = re.compile(r"\s*https://t\.co/\w+\s*$")
TCO_RE = re.compile(r"https://t\.co/\w+")

QUERY = """
query {
  posts(first: 50%(after)s, input: {
    organizationId: %(org)s,
    filter: { status: [sent], dueAt: { start: %(since)s } },
    sort: [{ field: dueAt, direction: asc }]
  }) {
    pageInfo { endCursor hasNextPage }
    edges { node {
      id text via channelService dueAt sentAt externalLink
      assets { type mimeType source thumbnail ... on ImageAsset { image { altText } } }
    } }
  }
}
"""


def log(msg: str) -> None:
    print(msg, flush=True)


def gql(query: str) -> dict:
    key = os.environ.get("BUFFER_API_KEY", "").strip()
    if not key:
        raise RuntimeError("BUFFER_API_KEY が設定されていません（GitHub の Secrets を確認）")
    body = json.dumps({"query": query}).encode()
    req = urllib.request.Request(API, data=body, method="POST", headers={
        "Authorization": f"Bearer {key}", "Content-Type": "application/json", "User-Agent": "my-page-activity"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                res = json.load(r)
            if res.get("errors"):
                raise RuntimeError(f"Buffer API エラー: {json.dumps(res['errors'], ensure_ascii=False)[:500]}")
            return res["data"]
        except urllib.error.HTTPError as e:
            text = e.read().decode("utf-8", "replace")[:500]
            if e.code == 429 and attempt < 2:
                wait = int(e.headers.get("retry-after", "30") or 30)
                log(f"レート制限（429）。{wait}秒待って再試行します")
                time.sleep(min(max(wait, 5), 120))
                continue
            hint = {401: "API キーが無効です。BUFFER_API_KEY を確認してください",
                    403: "この操作の権限がありません",
                    429: "API の利用上限に達しました（無料プランは 1 チャンネル 30 日で 1,000 回）"}.get(e.code, "")
            raise RuntimeError(f"Buffer API エラー {e.code}: {hint} {text}") from None
    raise RuntimeError("Buffer API の再試行に失敗しました")


def fetch_posts(since: dt.datetime) -> list[dict]:
    posts, after = [], ""
    for _ in range(MAX_PAGES):
        data = gql(QUERY % {
            "org": json.dumps(ORG_ID),
            "since": json.dumps(since.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")),
            "after": f", after: {json.dumps(after)}" if after else "",
        })["posts"]
        posts += [e["node"] for e in data["edges"]]
        if not data["pageInfo"]["hasNextPage"]:
            break
        after = data["pageInfo"]["endCursor"]
    return posts


def parse_time(s: str) -> dt.datetime:
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(JST)


def posted_at(p: dict) -> dt.datetime:
    """実際に公開された日時（sentAt）。ない場合だけ予定日時（dueAt）。"""
    return parse_time(p.get("sentAt") or p["dueAt"])


def norm(text: str) -> str:
    """まとめるための比較用の本文（URL・#・空白を除く。Threads は # が1つしか付けられないため）。"""
    return re.sub(r"\s+", "", URL_RE.sub("", text or "").replace("#", ""))


def link_of(p: dict) -> str:
    url = p.get("externalLink") or ""
    if p["channelService"] == "twitter":
        m = X_STATUS_RE.search(url)
        return f"https://x.com/{X_USERNAME}/status/{m.group(1)}" if m else url
    return url


def x_id(p: dict) -> str:
    m = X_STATUS_RE.search(p.get("externalLink") or "") if p["channelService"] == "twitter" else None
    return m.group(1) if m else ""


def group_posts(posts: list[dict]) -> list[list[dict]]:
    groups: list[list[dict]] = []
    for p in sorted(posts, key=posted_at):
        if p["channelService"] not in SERVICE_ORDER:
            continue
        t, key = posted_at(p), norm(p["text"])
        window = GROUP_WINDOW if key else dt.timedelta(minutes=10)
        for g in groups:
            g0 = g[0]
            if (norm(g0["text"]) == key and abs(posted_at(g0) - t) <= window
                    and p["channelService"] not in {m["channelService"] for m in g}):
                g.append(p)
                break
        else:
            groups.append([p])
    return groups


def asset_rank(p: dict) -> tuple:
    """写真を取る投稿の優先順位：Buffer から送ったもの → X → その他。画像がないものは最後。"""
    srcs = [a.get("source", "") for a in p.get("assets", [])]
    if not srcs:
        return (9,)
    if any("buffer-media-uploads" in s or "drive.google.com" in s for s in srcs):
        return (0, SERVICE_ORDER[p["channelService"]])
    if any("pbs.twimg.com" in s for s in srcs):
        return (1,)
    return (2, SERVICE_ORDER[p["channelService"]])


def x_lookup(tid: str) -> tuple[str, str, list[dict]] | None:
    """X API で1件だけ取り直す。戻り値は（本文, 引用元URL, 写真・動画）。

    Buffer は長い投稿を途中で切り、写真や引用元を t.co の短縮URLにしていることがある。
    """
    if not os.environ.get("X_BEARER_TOKEN", "").strip():
        return None
    import fetch_x   # 同じフォルダの X 用スクリプト（API 呼び出しと本文の整形を再利用）
    res = fetch_x.api_get(f"/tweets/{tid}", {
        "tweet.fields": "created_at,entities,attachments,referenced_tweets,note_tweet",
        "expansions": "attachments.media_keys",
        "media.fields": "type,url,preview_image_url,width,height,alt_text",
    })
    t = res.get("data")
    if not t:
        return None
    media = {m["media_key"]: m for m in res.get("includes", {}).get("media", [])}
    assets = []
    for key in t.get("attachments", {}).get("media_keys", []):
        m = media.get(key) or {}
        if m.get("type") == "photo" and m.get("url"):
            assets.append({"type": "image", "source": m["url"], "image": {"altText": m.get("alt_text", "")}})
        elif m.get("preview_image_url"):
            assets.append({"type": "video", "thumbnail": m["preview_image_url"], "source": ""})
    text, quoted = fetch_x.clean_text(t)
    return text, quoted, assets


def download(url: str) -> bytes:
    if "pbs.twimg.com/media/" in url and "?" not in url:
        url += "?name=large"
    req = urllib.request.Request(url, headers={"User-Agent": "my-page-activity"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def save_photo(data: bytes, dest: Path) -> tuple[int, int]:
    """縮小して EXIF を付けずに JPEG で保存する。"""
    from PIL import Image, ImageOps

    im = Image.open(io.BytesIO(data))
    im = ImageOps.exif_transpose(im)          # 向きを反映してから EXIF を捨てる
    if im.mode not in ("RGB", "L"):
        bg = Image.new("RGB", im.size, "white")
        bg.paste(im, mask=im.convert("RGBA").split()[-1])
        im = bg
    im.thumbnail((PHOTO_MAX, PHOTO_MAX), Image.LANCZOS)
    dest.parent.mkdir(parents=True, exist_ok=True)
    im.save(dest, "JPEG", quality=82, optimize=True, progressive=True)   # exif を渡さない＝削除
    return im.size


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def existing_posts() -> list[tuple[Path, dict]]:
    return [(f, load_json(f)) for f in sorted(POSTS_DIR.glob("*.json"))]


def find_existing(group: list[dict], existing: list[tuple[Path, dict]]) -> tuple[Path, dict] | None:
    ids = {m["id"] for m in group}
    xids = {x_id(m) for m in group} - {""}
    key, t = norm(group[0]["text"]), posted_at(group[0])
    services = {SERVICE_KEY[m["channelService"]] for m in group}
    for f, d in existing:
        if ids & set(d.get("buffer_ids", [])) or d.get("id") in xids:
            return f, d
    for f, d in existing:          # X API 時代のファイルや、後から別の SNS に送った分
        have = {l["service"] for l in d.get("links") or []} or ({"x"} if d.get("url") else set())
        if have & services:        # 同じ SNS の投稿がすでにあるなら、本文が同じでも別の投稿
            continue
        if key and norm(d.get("text", "")) == key and abs(dt.datetime.fromisoformat(d["created_at"]) - t) <= GROUP_WINDOW:
            return f, d
    return None


def build_record(group: list[dict], result: dict) -> tuple[Path, dict]:
    group = sorted(group, key=lambda m: SERVICE_ORDER[m["channelService"]])
    created = min(posted_at(m) for m in group)
    pid = next((x_id(m) for m in group if x_id(m)), "") or min(m["id"] for m in group)
    # 本文：Buffer から送ったもの（X → Instagram → Threads の順）を優先。直接投稿の X は写真の t.co を含むことがある
    text_src = next((m for m in group if m["via"] == "buffer"), group[0])
    text = text_src["text"].strip()
    best = min(group, key=asset_rank)
    assets, note, quoted_url = best.get("assets", []), [], ""
    xs = next((m for m in group if m["channelService"] == "twitter" and x_id(m)), None)
    if not assets and xs and TCO_RE.search(xs["text"]):   # 直接投稿で Buffer が写真を返さなかった
        try:
            hit = x_lookup(x_id(xs))
        except Exception as e:
            hit = None
            log(f"  X API での取り直しに失敗 {x_id(xs)}: {e}")
        if hit:
            x_text, quoted_url, assets = hit
            if text_src is xs:
                text = x_text
            result["x_lookups"] = result.get("x_lookups", 0) + 1
    photos, videos = [], []
    for i, a in enumerate(assets, 1):
        dest = IMG_DIR / f"{created:%Y}" / f"{created:%m}" / f"{pid}-{i}.jpg"
        rel = dest.relative_to(ROOT).as_posix()
        try:
            if a.get("type") == "image":
                if DRY:
                    photos.append({"src": rel, "source": a["source"]})
                    continue
                w, h = save_photo(download(a["source"]), dest)
                photos.append({"src": rel, "width": w, "height": h, "alt": (a.get("image") or {}).get("altText", "")})
                result["photos"] += 1
            elif a.get("type") == "video" and a.get("thumbnail"):   # 動画はサムネイルだけ保存して元の投稿へリンク
                if DRY:
                    videos.append({"poster": rel})
                    continue
                w, h = save_photo(download(a["thumbnail"]), dest)
                videos.append({"poster": rel, "width": w, "height": h, "type": "video"})
        except Exception as e:  # 写真1枚の失敗で全体を止めない
            log(f"  写真の取得に失敗 {pid}-{i}: {e}")
            note.append(f"写真{i}枚目の取得に失敗")
    if (photos or videos) and text_src["via"] != "buffer" and TCO_RE.search(text):
        text = TRAILING_TCO_RE.sub("", text).strip()
    elif not (photos or videos) and TCO_RE.search(text):
        note.append("写真やリンクが取れていない可能性あり（元の投稿を確認）")
    links = [{"service": SERVICE_KEY[m["channelService"]], "url": link_of(m)} for m in group if link_of(m)]
    rec = {
        "id": pid,
        "url": links[0]["url"] if links else "",
        "links": links,
        "created_at": created.isoformat(timespec="seconds"),
        "kind": "quote" if quoted_url else "post",
        "text": text,
        "quoted_url": quoted_url,
        "photos": photos,
        "videos": videos,
        "status": "pending",
        "title": "",
        "note": "、".join(note),
        "source": "buffer",
        "buffer_ids": sorted(m["id"] for m in group),
    }
    return POSTS_DIR / f"{created:%Y-%m-%d}_{pid}.json", rec


def merge_links(d: dict, group: list[dict]) -> bool:
    """既存ファイルに、まだないSNSのリンクと Buffer ID を足す。status などは変えない。"""
    links = d.get("links") or ([{"service": "x", "url": d["url"]}] if d.get("url") else [])
    have = {l["service"] for l in links}
    ids = set(d.get("buffer_ids", []))
    changed = False
    for m in sorted(group, key=lambda m: SERVICE_ORDER[m["channelService"]]):
        s, url = SERVICE_KEY[m["channelService"]], link_of(m)
        if url and s not in have:
            links.append({"service": s, "url": url})
            have.add(s)
            changed = True
        if m["id"] not in ids:
            ids.add(m["id"])
            changed = True
    if changed:
        d["links"], d["buffer_ids"] = links, sorted(ids)
    return changed


def main() -> int:
    started = dt.datetime.now(JST).isoformat(timespec="seconds")
    result = {"started_at": started, "source": "buffer", "status": "ok", "fetched": 0, "new_posts": 0,
              "updated_posts": 0, "photos": 0, "error": None}
    # 直前に fetch_x.py が動いていれば、その結果も残す（同じワークフローの中で続けて実行する）
    x_run = load_json(LAST_RUN) if LAST_RUN.exists() else {}
    if x_run.get("source") is None and x_run.get("started_at") and \
            dt.datetime.now(JST) - dt.datetime.fromisoformat(x_run["started_at"]) < dt.timedelta(minutes=30):
        result["x"] = x_run
    try:
        state = load_json(STATE_FILE) if STATE_FILE.exists() else {}
        last = state.get("buffer_newest_due")
        since = (parse_time(last) - OVERLAP) if last else parse_time(DEFAULT_SINCE)
        log(f"{since:%Y-%m-%d %H:%M} 以降に送信された投稿を取得します")

        posts = fetch_posts(since)
        result["fetched"] = len(posts)
        log(f"取得した投稿: {len(posts)} 件（SNS ごとに数えた件数）")

        existing = existing_posts()
        for g in group_posts(posts):
            services = "・".join(SERVICE_KEY[m["channelService"]] for m in g)
            hit = find_existing(g, existing)
            if hit:
                f, d = hit
                if merge_links(d, g):
                    result["updated_posts"] += 1
                    log(f"  ~ {f.name}（リンク追加: {services}）")
                    if not DRY:
                        save_json(f, d)
                continue
            path, rec = build_record(g, result)
            result["new_posts"] += 1
            log(f"  + {path.name}（{services} / 写真 {len(rec['photos'])} / 動画 {len(rec['videos'])}）{rec['note']}")
            if DRY:
                log("    " + rec["text"][:60].replace("\n", " "))
                continue
            save_json(path, rec)
            existing.append((path, rec))

        if posts and not DRY:
            state["buffer_newest_due"] = max(parse_time(p["dueAt"]) for p in posts).isoformat(timespec="seconds")
            state["updated_at"] = dt.datetime.now(JST).isoformat(timespec="seconds")
            save_json(STATE_FILE, state)
    except Exception as e:
        result["status"] = "error"
        result["error"] = str(e)
        log(f"エラー: {e}")
    finally:
        if not DRY:
            result["finished_at"] = dt.datetime.now(JST).isoformat(timespec="seconds")
            if "x" in result:   # コミットメッセージ用の新規件数は X 分と合計する
                result["new_posts_buffer"] = result["new_posts"]
                result["new_posts"] += result["x"].get("new_posts", 0)
                if result["x"].get("status") == "error":
                    result["status"], result["error"] = "error", f"X: {result['x'].get('error')}"
            save_json(LAST_RUN, result)
    return 0 if result["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
