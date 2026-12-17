#!/usr/bin/env python3
"""activity/posts/*.json から活動報告ページを作る。

- status が "published" の投稿だけを掲載（pending / hidden は載せない）
- activity/index.html を生成
- トップページ index.html の <!-- ACTIVITY:START --> 〜 <!-- ACTIVITY:END --> に最新3件を差し込む

使い方:  python3 scripts/build_activity.py
"""
from __future__ import annotations

import datetime as dt
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
POSTS_DIR = ROOT / "activity" / "posts"
OUT = ROOT / "activity" / "index.html"
ASSETSIGNORE = ROOT / ".assetsignore"
SITEMAP = ROOT / "sitemap.xml"
SITE = "https://www.nobuko.link"
HOME = ROOT / "index.html"
WEEK = "月火水木金土日"
URL_RE = re.compile(r"https?://[^\s<>\"']+")
TAG_RE = re.compile(r"(?<![\w&])#([^\s#。、！？!?,.()（）「」]+)")


def load_posts() -> list[dict]:
    posts = []
    for f in sorted(POSTS_DIR.glob("*.json")):
        p = json.loads(f.read_text(encoding="utf-8"))
        if p.get("status") == "published":
            posts.append(p)
    # 新しい順。X の投稿IDは数字、Buffer の投稿IDは英数字なので、日時で並べる
    posts.sort(key=lambda p: (dt.datetime.fromisoformat(p["created_at"]), p["id"]), reverse=True)
    return posts


def jdate(iso: str) -> str:
    d = dt.datetime.fromisoformat(iso)
    return f"{d.year}年{d.month}月{d.day}日（{WEEK[d.weekday()]}）"


def rich(text: str) -> str:
    """本文をHTMLに：エスケープ → URL・ハッシュタグをリンク化 → 改行を <br>。"""
    out, pos = [], 0
    for m in URL_RE.finditer(text):
        out.append(_tags(html.escape(text[pos:m.start()])))
        url = m.group(0).rstrip("）)」.,、。")
        tail = m.group(0)[len(url):]
        shown = re.sub(r"^https?://(www\.)?", "", url)
        shown = shown if len(shown) <= 40 else shown[:38] + "…"
        out.append(f'<a href="{html.escape(url)}" target="_blank" rel="noopener">{html.escape(shown)}</a>{html.escape(tail)}')
        pos = m.end()
    out.append(_tags(html.escape(text[pos:])))
    return "".join(out).replace("\n", "<br>")


def _tags(s: str) -> str:
    return TAG_RE.sub(lambda m: f'<a class="tag" href="https://x.com/hashtag/{m.group(1)}" target="_blank" rel="noopener">#{m.group(1)}</a>', s)


def title_of(p: dict) -> str:
    if p.get("title"):
        return p["title"]
    first = (p.get("text") or "").strip().splitlines()[0] if p.get("text") else "活動報告"
    return first if len(first) <= 32 else first[:31] + "…"


def visible_photos(p: dict) -> list[dict]:
    """"hidden": true を付けた写真（掲載の了解待ち・他者の画像など）は載せない。"""
    return [ph for ph in p.get("photos", []) if not ph.get("hidden")]


LINK_LABEL = {"x": "𝕏 元の投稿を見る →", "instagram": "Instagram で見る →", "threads": "Threads で見る →"}


def links_of(p: dict) -> list[dict]:
    """元の投稿へのリンク。Buffer から取得した投稿は SNS ごとのリンクを持つ。古いデータは X のリンクだけ。"""
    return p.get("links") or ([{"service": "x", "url": p["url"]}] if p.get("url") else [])


def links_html(p: dict) -> str:
    out = [f'<a class="src" href="{html.escape(l["url"])}" target="_blank" rel="noopener">{LINK_LABEL.get(l["service"], "元の投稿を見る →")}</a>'
           for l in links_of(p)]
    if p.get("quoted_url"):
        out.append(f'<a class="src" href="{html.escape(p["quoted_url"])}" target="_blank" rel="noopener">引用元の投稿を見る →</a>')
    return "".join(out)


def media_html(p: dict, prefix: str) -> str:
    items = []
    for ph in visible_photos(p):
        alt = html.escape(ph.get("alt") or title_of(p))
        items.append(f'<a href="{prefix}{ph["src"]}" target="_blank"><img src="{prefix}{ph["src"]}" alt="{alt}" '
                     f'width="{ph["width"]}" height="{ph["height"]}" loading="lazy"></a>')
    for v in p.get("videos", []):
        items.append(f'<a class="video" href="{html.escape(p["url"])}" target="_blank" rel="noopener" aria-label="元の投稿で動画を見る">'
                     f'<img src="{prefix}{v["poster"]}" alt="動画のサムネイル" width="{v["width"]}" height="{v["height"]}" loading="lazy"></a>')
    if not items:
        return ""
    return f'<div class="media n{min(len(items), 4)}">' + "".join(items[:4]) + "</div>"


def article_html(p: dict) -> str:
    """引用した記事のリンクカード。記事の写真は使わず、題名・媒体名・配信日だけを載せる。"""
    a = p.get("article")
    if not a:
        return ""
    e = html.escape
    host = re.sub(r"^https?://(www\.)?([^/]+).*$", r"\2", a["url"])
    return (f'<a class="linkcard" href="{e(a["url"])}" target="_blank" rel="noopener"><span class="lc-ic" aria-hidden="true">'
            '<svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round">'
            '<path d="M8 9h26v27a4 4 0 0 0 4 4H12a4 4 0 0 1-4-4z"/><path d="M34 18h6v18a4 4 0 0 1-4 4"/><path d="M14 16h14v7H14zM14 29h14M14 34h9"/></svg></span>'
            f'<span class="lc-tx"><small>{e(a["source"])}・{e(a["date"])}配信</small><b>{e(a["title"])}</b><small>{e(host)}</small></span></a>')


def quote_html(p: dict) -> str:
    """引用元の投稿を X の公式の埋め込みで表示する（アイコンも本文も X から出る。こちらでは複製も要約もしない）。"""
    m = re.search(r"/status/(\d+)", p.get("quoted_url") or "")
    if not (p.get("embed_quote") and m):
        return ""
    return (f'<iframe class="x-embed" data-tweet="{m.group(1)}" src="https://platform.twitter.com/embed/Tweet.html?id={m.group(1)}&amp;lang=ja&amp;dnt=true&amp;theme=light" '
            'title="引用元の X の投稿" loading="lazy" scrolling="no"></iframe>')


def body_of(p: dict) -> str:
    """リンクカードを出す記事の URL は、本文の末尾から省く（X の表示と同じ）。"""
    t = p.get("text", "")
    return t.replace(p["article"]["url"], "").rstrip() if p.get("article") else t


def body_html(p: dict) -> str:
    """本文。"youtube" に動画IDがあれば、本文中のその動画の URL のすぐ下に再生画面を置く。"""
    out, vid = rich(body_of(p)), p.get("youtube")
    if not vid:
        return out
    player = (f'<iframe class="yt-embed" src="https://www.youtube-nocookie.com/embed/{html.escape(vid)}" title="{html.escape(title_of(p))}（YouTube）" '
              'loading="lazy" referrerpolicy="strict-origin-when-cross-origin" allow="encrypted-media; picture-in-picture; fullscreen" allowfullscreen></iframe>')
    new, n = re.subn(rf'(<a href="[^"]*{re.escape(vid)}[^"]*"[^>]*>[^<]*</a>)(?:<br>)?', lambda m: m.group(1) + player, out, count=1)
    return new if n else out + player


def cover_html(p: dict) -> str:
    c = [x for x in p.get("photos", []) if x.get("cover")]
    return f'<div class="cover">{media_html({**p, "photos": c, "videos": []}, "../")}</div>\n      ' if c else ""


def band_css() -> str:
    m = re.search(r'\.sg-hero \{[^}]*?background: (url\("[^"]*"\))', HOME.read_text(encoding="utf-8"))
    return m.group(1) if m else "none"


def tail_css() -> str:
    """ヘッダーの波の下で薄くしていく青海波（トップページの .hero-tail と同じ模様）。"""
    m = re.search(r'\.hero-tail::before \{[^}]*?background: (url\("[^"]*"\))', HOME.read_text(encoding="utf-8"))
    return m.group(1) if m else "none"


def foot_css() -> str:
    """フッターの青い青海波（トップページ・サポーター募集ページの .sg-foot と同じ模様）。"""
    m = re.search(r'\.sg-foot \{[^}]*?background: (url\("[^"]*"\))', HOME.read_text(encoding="utf-8"))
    return m.group(1) if m else "none"


PAGE = """<!DOCTYPE html>
<html lang="ja">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>活動報告｜鈴木のぶこ 日本保守党 東京都江東区 政策委員</title>
  <meta name="description" content="日本保守党 東京都江東区 政策委員 鈴木伸子（すずき のぶこ）の活動報告。街頭活動や区政の調査など、日々の活動を記録しています。">
  <link rel="canonical" href="https://www.nobuko.link/activity/">
  <meta property="og:site_name" content="鈴木のぶこ 公式サイト">
  <meta property="og:locale" content="ja_JP">
  <meta property="og:type" content="website">
  <meta property="og:title" content="活動報告｜鈴木のぶこ 日本保守党 東京都江東区 政策委員">
  <meta property="og:description" content="街頭活動や区政の調査など、江東区での日々の活動を記録しています。">
  <meta property="og:url" content="https://www.nobuko.link/activity/">
  <meta property="og:image" content="https://www.nobuko.link/img/og-image.jpg">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:creator" content="@petit_tama3">
  <script type="application/ld+json">{{"@context": "https://schema.org", "@graph": [{{"@type": "CollectionPage", "@id": "https://www.nobuko.link/activity/", "url": "https://www.nobuko.link/activity/", "name": "活動報告｜鈴木のぶこ", "inLanguage": "ja", "about": {{"@id": "https://www.nobuko.link/#person"}}, "isPartOf": {{"@id": "https://www.nobuko.link/#website"}}}}, {{"@type": "BreadcrumbList", "itemListElement": [{{"@type": "ListItem", "position": 1, "name": "トップ", "item": "https://www.nobuko.link/"}}, {{"@type": "ListItem", "position": 2, "name": "活動報告", "item": "https://www.nobuko.link/activity/"}}]}}]}}</script>
  <link rel="icon" href="../favicon.svg" type="image/svg+xml">
  <link rel="icon" href="../favicon.ico" sizes="32x32">
  <link rel="apple-touch-icon" href="../apple-touch-icon.png">
  <meta name="theme-color" content="#2b7fd4">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Zen+Maru+Gothic:wght@700;900&family=Noto+Sans+JP:wght@400;500;700&family=Quicksand:wght@700&display=swap" rel="stylesheet">
  <style>
    :root {{ --blue:#2b7fd4; --blue-deep:#1f63b0; --sky:#5bb8f0; --ice:#f0f8fe; --pink:#f07fa3; --text:#2b3a55; --muted:#66758f; --cream:#fffaf5; }}
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; font-family: "Noto Sans JP", system-ui, sans-serif; color: var(--text); background: var(--cream); line-height: 1.9; }}
    a {{ color: var(--blue-deep); }}
    .wrap {{ max-width: 760px; margin: 0 auto; padding: 0 16px; }}
    html {{ scroll-padding-top: 86px; }}
    header {{ position: relative; color: #fff; padding: 92px 0 110px; background: linear-gradient(150deg, #8fd0f5 0%, #5bb8f0 40%, #3d93e0 100%); overflow: hidden; }}
    header .wave {{ position: absolute; left: 0; right: 0; bottom: 0; height: 75px; background: {band} repeat-x 0 0 / 60px 75px; }}
    /* 上に固定した帯：いちばん上では透明、下へ進むと白くなる（トップページと同じ） */
    .bar {{ position: fixed; inset: 0 0 auto 0; z-index: 50; height: 70px; transition: background .3s, box-shadow .3s; }}
    .bar .wrap {{ display: grid; grid-template-columns: 1fr auto 1fr; align-items: center; gap: 8px; height: 100%; max-width: 1100px; }}
    .bar.scrolled {{ background: rgba(255,255,255,.96); -webkit-backdrop-filter: blur(8px); backdrop-filter: blur(8px); box-shadow: 0 4px 20px rgba(43,127,212,.12); }}
    .bar.scrolled .logo {{ color: var(--blue); }}
    .bar-title {{ font-family: "Zen Maru Gothic", sans-serif; font-weight: 900; font-size: 1.1rem; letter-spacing: .06em; color: var(--blue-deep); white-space: nowrap; opacity: 0; transform: translateY(6px); transition: opacity .25s, transform .25s; }}
    .bar.titled .bar-title {{ opacity: 1; transform: none; }}
    @media (max-width: 420px) {{ .bar-title {{ font-size: .95rem; letter-spacing: 0; }} .bar .logo {{ font-size: 1.15rem; }} .bar .logo small {{ font-size: .54rem; letter-spacing: .08em; }} .bar .back {{ font-size: .8rem; padding: 7px 13px; }} }}
    @media (max-width: 350px) {{ .bar-title {{ display: none; }} .bar .wrap {{ grid-template-columns: 1fr auto; }} }}
    @media (scripting: none) {{ .bar {{ background: rgba(255,255,255,.95); }} .bar .logo {{ color: var(--blue); }} }}
    @media (prefers-reduced-motion: reduce) {{ .bar, .bar * {{ transition: none !important; }} }}
    .logo {{ color: #fff; text-decoration: none; font-family: "Zen Maru Gothic", sans-serif; font-weight: 900; font-size: 1.4rem; letter-spacing: .06em; line-height: 1.2; white-space: nowrap; transition: color .3s; }}
    .logo small {{ display: block; font-size: .62rem; font-weight: 700; letter-spacing: .14em; line-height: 1; opacity: .9; }}
    .back {{ justify-self: end; color: #fff; text-decoration: none; font-weight: 700; font-size: .9rem; padding: 8px 18px; border-radius: 999px; background: var(--pink); box-shadow: 0 4px 14px rgba(240,127,163,.4); white-space: nowrap; }}
    h1 {{ margin: 26px 0 0; text-align: center; font-family: "Zen Maru Gothic", sans-serif; font-weight: 900; font-size: clamp(1.9rem, 6vw, 2.6rem); letter-spacing: .06em; text-shadow: 0 3px 18px rgba(31,99,176,.3); }}
    .en {{ display: block; text-align: center; font-family: "Quicksand", sans-serif; font-size: .85rem; letter-spacing: .2em; opacity: .95; }}
    /* ヘッダーの波の下：トップページと同じく、青海波を下に向けて薄くしながらクリーム色へ */
    /* 下に向かって青へ移り、青い青海波の帯につなげる（サポーター募集ページと同じ配色） */
    .page {{ position: relative; background: linear-gradient(#ffffff 0, #fffaf5 300px, #fffaf5 calc(100% - 520px), #a9dbf7 calc(100% - 260px), #7cc8f3 calc(100% - 150px), #2b7fd4 100%); }}
    .page::before {{
      content: ""; position: absolute; left: 0; right: 0; top: 0; height: 300px; pointer-events: none;
      background: {tail} 0 15px / 60px 30px;
      -webkit-mask-image: linear-gradient(to bottom, #000 0%, rgba(0,0,0,.55) 35%, rgba(0,0,0,.15) 70%, transparent 100%);
      mask-image: linear-gradient(to bottom, #000 0%, rgba(0,0,0,.55) 35%, rgba(0,0,0,.15) 70%, transparent 100%);
    }}
    main.wrap {{ position: relative; padding: 28px 16px 150px; }}
    .lead {{ width: fit-content; max-width: 100%; text-align: center; color: var(--muted); margin: 0 auto 28px; padding: 10px 24px; border-radius: 24px; background: rgba(255,255,255,.85); box-shadow: 0 6px 20px rgba(43,127,212,.08); }}
    article {{ background: #fff; border-radius: 26px; padding: 26px 24px; margin-bottom: 22px; box-shadow: 0 10px 28px rgba(43,127,212,.1); border: 2px solid #e3f1fc; }}
    time {{ display: inline-block; font-size: .82rem; font-weight: 700; color: #fff; background: var(--sky); padding: 2px 14px; border-radius: 999px; }}
    article h2 {{ margin: 10px 0 8px; font-family: "Zen Maru Gothic", sans-serif; font-weight: 900; font-size: 1.22rem; line-height: 1.5; color: var(--blue-deep); }}
    .body {{ margin: 0; font-size: .98rem; overflow-wrap: anywhere; }}
    .body a.tag {{ text-decoration: none; }}
    .linkcard {{ display: flex; margin-top: 14px; border: 1.5px solid #d6e9f8; border-radius: 16px; overflow: hidden; text-decoration: none; color: var(--text); background: #fff; }}
    .linkcard:hover {{ border-color: var(--sky); }} .linkcard:hover b {{ color: var(--blue-deep); text-decoration: underline; }}
    .lc-ic {{ flex: none; width: 88px; display: grid; place-items: center; background: var(--ice); color: var(--blue); }} .lc-ic svg {{ width: 44px; }}
    .lc-tx {{ padding: 12px 16px; min-width: 0; line-height: 1.55; }} .lc-tx b {{ display: block; margin: 2px 0; font-size: .95rem; }} .lc-tx small {{ display: block; color: var(--muted); font-size: .8rem; }}
    .yt-embed {{ display: block; width: 100%; aspect-ratio: 16 / 9; height: auto; margin: 10px 0 0; border: 0; border-radius: 18px; }}
    .x-embed {{ display: block; width: 100%; max-width: 550px; height: 460px; margin-top: 16px; border: 0; }}
    @media (max-width: 560px) {{ .x-embed {{ height: 560px; }} }}
    .cover .media {{ margin: 4px 0 16px; }}
    .media {{ display: grid; gap: 6px; margin-top: 16px; border-radius: 18px; overflow: hidden; }}
    .media.n2, .media.n4 {{ grid-template-columns: 1fr 1fr; }}
    .media.n3 {{ grid-template-columns: 2fr 1fr; grid-template-rows: 1fr 1fr; }}
    .media.n3 a:first-child {{ grid-row: span 2; }}
    .media a {{ display: block; position: relative; background: var(--ice); }}
    .media img {{ display: block; width: 100%; height: 100%; object-fit: cover; max-height: 520px; }}
    .media.n1 img, .media.n2 img, .media.n3 img, .media.n4 img {{ aspect-ratio: 4 / 3; }}
    .media .video::after {{ content: "▶"; position: absolute; inset: 0; margin: auto; width: 56px; height: 56px; border-radius: 50%; display: grid; place-items: center; background: rgba(31,99,176,.8); color: #fff; font-size: 1.3rem; }}
    .posts {{ position: relative; }}
    article:target {{ border-color: var(--sky); }}
    .cal {{ max-width: 380px; margin: 0 auto 28px; outline: none; }}
    .cal-in {{ background: #fff; border: 2px solid #e3f1fc; border-radius: 26px; padding: 16px 16px 14px; box-shadow: 0 10px 28px rgba(43,127,212,.1); }}
    .cal-head {{ display: flex; align-items: center; justify-content: space-between; margin-bottom: 6px; }}
    .cal-title {{ margin: 0; font-family: "Zen Maru Gothic", sans-serif; font-weight: 900; font-size: 1.1rem; color: var(--blue-deep); line-height: 1.4; }}
    .cal-nav {{ width: 44px; height: 44px; padding: 0 0 4px; border: 0; border-radius: 50%; background: var(--ice); color: var(--blue-deep); font: 700 1.6rem/1 sans-serif; cursor: pointer; }}
    .cal-nav:hover:not(:disabled) {{ background: #d9edfb; }} .cal-nav:disabled {{ opacity: .35; cursor: default; }}
    .cal-table {{ width: 100%; border-collapse: collapse; table-layout: fixed; text-align: center; line-height: 1; }}
    .cal-table th {{ padding: 6px 0; font-size: .75rem; font-weight: 700; color: var(--muted); }}
    .cal-table th:first-child {{ color: #c8446c; }} .cal-table th:last-child {{ color: var(--blue-deep); }}
    .cal-table td {{ height: 44px; padding: 2px; }}
    .cal-table td > * {{ position: relative; display: grid; place-items: center; width: 40px; height: 40px; max-width: 100%; margin: auto; border-radius: 50%; font-size: .9rem; color: var(--muted); }}
    .cal-table .cal-hit {{ background: var(--blue); color: #fff; font-weight: 700; text-decoration: none; }}
    .cal-table .cal-hit:hover {{ background: var(--blue-deep); }}
    .cal-table .cal-today {{ box-shadow: 0 0 0 2px #fff, 0 0 0 4px var(--pink); }}
    .cal-hit i {{ position: absolute; top: -3px; right: -3px; min-width: 17px; height: 17px; padding: 0 4px; border: 1.5px solid #fff; border-radius: 99px; background: #c8446c; font: 700 10px/14px sans-serif; box-sizing: border-box; }}
    .cal-nav:focus-visible, .cal-hit:focus-visible, .cal-fab:focus-visible {{ outline: 3px solid var(--pink); outline-offset: 2px; }}
    .cal-note {{ margin: 8px 0 0; font-size: .75rem; line-height: 1.6; color: var(--muted); text-align: center; }}
    .cal-fab {{ position: fixed; right: 14px; bottom: 16px; z-index: 5; padding: 7px 16px; border: 2px solid #fff; border-radius: 99px; background: var(--blue-deep); color: #fff; font-size: .88rem; font-weight: 700; text-decoration: none; box-shadow: 0 6px 18px rgba(31,99,176,.35); }}
    .cal[hidden], .cal-fab[hidden] {{ display: none; }}
    @media (min-width: 1264px) {{   /* 広い画面では、記事の右の余白に固定する */
      .cal {{ position: absolute; left: 100%; top: 0; bottom: 22px; width: 232px; margin: 0 0 0 18px; }}
      .cal-in {{ position: sticky; top: 86px; padding: 12px 12px 10px; }}
      .cal-nav {{ width: 32px; height: 32px; font-size: 1.3rem; }} .cal-title {{ font-size: 1rem; }}
      .cal-table td {{ height: 31px; padding: 1px; }} .cal-table td > * {{ width: 28px; height: 28px; font-size: .8rem; }}
      .cal-hit i {{ top: -5px; right: -5px; min-width: 15px; height: 15px; padding: 0 3px; font-size: 9px; line-height: 12px; }}
      .cal-fab {{ display: none; }}
    }}
    .links {{ display: flex; flex-wrap: wrap; gap: 4px 20px; margin-top: 14px; }}
    .src {{ display: inline-flex; align-items: center; gap: 6px; font-size: .85rem; font-weight: 700; text-decoration: none; }}
    .empty {{ text-align: center; color: var(--muted); background: #fff; border-radius: 26px; padding: 40px 20px; }}
    /* フッター：トップページ・サポーター募集ページと同じ青い青海波の帯 */
    .sg-foot {{ height: 75px; background: {foot} repeat-x 0 0 / 60px 75px; }}
    .ga-note {{ max-width: 720px; margin: 0 auto 10px; padding: 0 16px; font-size: .72rem; line-height: 1.7; letter-spacing: 0; opacity: .85; }}
    .ga-note a {{ color: inherit; }}
    footer {{ background: #1f63b0; color: #d4e8f8; padding: 6px 0 30px; text-align: center; font-size: .85rem; letter-spacing: .06em; }}
    /* 「カレンダーに戻る」が出る幅では、著作権表示に重ならないよう下を空ける */
    @media (max-width: 1263px) {{ footer {{ padding-bottom: 78px; }} }}
  </style>
  <script src="/js/analytics.js" defer></script>
  <script src="/js/x-embed.js" defer></script>
  <script src="/js/page-bar.js" defer></script>
  <script src="/js/activity-calendar.js" defer></script>
</head>
<body>
  <header>
    <div class="bar" id="bar">
      <div class="wrap">
        <a class="logo" href="../"><small>東京都江東区 政策委員</small>鈴木のぶこ</a>
        <span class="bar-title" aria-hidden="true">活動報告</span>
        <a class="back" href="../">トップへ戻る</a>
      </div>
    </div>
    <div class="wrap">
      <h1>活動報告</h1>
      <span class="en">ACTIVITY REPORT</span>
    </div>
    <div class="wave" aria-hidden="true"></div>
  </header>
  <div class="page">
  <main class="wrap">
    <p class="lead">街頭活動や区政の調査など、日々の活動を記録しています。</p>
    <div class="posts">
    <section class="cal" id="calendar" aria-label="投稿日カレンダー" tabindex="-1" hidden></section>
{items}
    </div>
    <a class="cal-fab" id="cal-fab" href="#calendar" hidden>カレンダーに戻る</a>
  </main>
  <div class="sg-foot" aria-hidden="true"></div>
  </div>
  <footer><p class="ga-note">このサイトでは、アクセス状況を知るために Google アナリティクスを使っています（Cookie を使い、個人を特定しない形でデータを集めます）。<a href="https://policies.google.com/technologies/partner-sites?hl=ja" target="_blank" rel="noopener">Google によるデータの使用について</a></p>&copy; 2026 鈴木のぶこ</footer>
</body>
</html>
"""

ARTICLE = """    <article id="p{id}">
      <time datetime="{iso}">{date}</time>
      <h2>{title}</h2>
      {cover}<p class="body">{body}</p>
      {card}{media}
      <div class="links">{links}</div>
    </article>"""

CARD = """          <a class="act-card" href="activity/#p{id}">
            {thumb}<span class="act-meta"><time datetime="{iso}">{date}</time><b>{title}</b></span>
          </a>"""


def build() -> None:
    posts = load_posts()
    items = "\n".join(ARTICLE.format(
        id=p["id"], iso=p["created_at"], date=jdate(p["created_at"]), title=html.escape(title_of(p)),
        body=body_html(p), card=quote_html(p) + article_html(p),
        cover=cover_html(p), media=media_html({**p, "photos": [x for x in p.get("photos", []) if not x.get("cover")]}, "../"), links=links_html(p),
    ) for p in posts) or '    <p class="empty">活動報告は準備中です。</p>'
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(PAGE.format(band=band_css(), tail=tail_css(), foot=foot_css(), items=items), encoding="utf-8")

    # トップページの最新3件
    cards = []
    for p in posts[:3]:
        img = (visible_photos(p) or [{}])[0].get("src") or (p.get("videos") or [{}])[0].get("poster")
        thumb = f'<img src="{img}" alt="" width="160" height="120" loading="lazy">' if img else '<span class="act-noimg" aria-hidden="true"></span>'
        if not img and p.get("youtube"):   # 動画のアイキャッチ（YouTube から直接表示する）
            thumb = f'<img class="yt" src="https://i.ytimg.com/vi/{html.escape(p["youtube"])}/mqdefault.jpg" alt="" width="160" height="90" loading="lazy">'
        cards.append(CARD.format(id=p["id"], iso=p["created_at"], date=jdate(p["created_at"]), title=html.escape(title_of(p)), thumb=thumb))
    block = ""
    if cards:
        block = ('\n        <div class="act-latest reveal">\n          <h3>最新の活動報告</h3>\n'
                 + "\n".join(cards)
                 + '\n          <a class="act-more" href="activity/">活動報告をすべて見る →</a>\n        </div>\n        ')
    src = HOME.read_text(encoding="utf-8")
    new = re.sub(r"(<!-- ACTIVITY:START -->).*?(<!-- ACTIVITY:END -->)", lambda m: m.group(1) + block + m.group(2), src, flags=re.S)
    if new == src and "<!-- ACTIVITY:START -->" not in src:
        raise SystemExit("index.html に ACTIVITY マーカーがありません")
    HOME.write_text(new, encoding="utf-8")
    hidden_imgs = write_assetsignore(posts)
    write_sitemap(posts)
    print(f"掲載 {len(posts)} 件 → activity/index.html、トップに {len(cards)} 件、非公開の写真 {hidden_imgs} 枚、sitemap.xml")


def write_assetsignore(posts: list[dict]) -> int:
    """掲載していない写真（非掲載・未確認の投稿の写真、hidden の写真）を公開対象から外す。"""
    used = set()
    for p in posts:
        used.update(ph["src"] for ph in visible_photos(p))
        used.update(v["poster"] for v in p.get("videos", []))
    imgs = sorted(f.relative_to(ROOT).as_posix() for f in (ROOT / "img" / "activity").rglob("*") if f.is_file())
    hidden = [f"/{x}" for x in imgs if x not in used]
    src = ASSETSIGNORE.read_text(encoding="utf-8")
    new = re.sub(r"(# BEGIN unpublished-images\n).*?(# END unpublished-images)",
                 lambda m: m.group(1) + "".join(h + "\n" for h in hidden) + m.group(2), src, flags=re.S)
    if "# BEGIN unpublished-images" not in src:
        raise SystemExit(".assetsignore に unpublished-images の区切りがありません")
    ASSETSIGNORE.write_text(new, encoding="utf-8")
    return len(hidden)


def write_sitemap(posts: list[dict]) -> None:
    """検索エンジン向けのサイトマップ。更新日は最新の掲載投稿の日付。"""
    last = posts[0]["created_at"][:10] if posts else dt.date.today().isoformat()
    urls = [("/", last, "1.0"), ("/activity/", last, "0.8")]
    body = "".join(f"  <url><loc>{SITE}{u}</loc><lastmod>{d}</lastmod><priority>{pr}</priority></url>\n" for u, d, pr in urls)
    SITEMAP.write_text('<?xml version="1.0" encoding="UTF-8"?>\n'
                       '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + body + "</urlset>\n", encoding="utf-8")


if __name__ == "__main__":
    build()
