/*
 * アクセス解析（Google アナリティクス 4）
 *
 * - 下の MEASUREMENT_ID に GA4 の測定 ID（G- で始まる）を入れると計測が始まる。
 *   "G-XXXXXXXXXX" のままなら何もしない。
 * - 記録するもの
 *   ・ページの表示（GA4 の標準。参照元＝どの SNS から来たかもここで分かる）
 *   ・section_view … トップの各項目（チラシ・想い・活動・プロフィール…）が画面に1秒以上表示された
 *   ・post_view    … 活動報告の各投稿が画面に1秒以上表示された
 *   ・flyer_open / sns_click / mail_click / activity_click / source_click … 各リンクのクリック
 * - 自分のアクセスを数えないようにするには、その端末のブラウザで
 *   https://www.nobuko.link/?notrack=1 を一度開く（?notrack=0 で元に戻る）。
 */
(function () {
  var MEASUREMENT_ID = "G-M0FN31XV2N";
  if (!/^G-[A-Z0-9]+$/.test(MEASUREMENT_ID) || MEASUREMENT_ID === "G-XXXXXXXXXX") return;

  try {
    var q = new URLSearchParams(location.search).get("notrack");
    if (q === "1") localStorage.setItem("notrack", "1");
    if (q === "0") localStorage.removeItem("notrack");
    if (localStorage.getItem("notrack") === "1") return;
  } catch (e) { /* localStorage が使えない環境では普通に計測する */ }

  var s = document.createElement("script");
  s.async = true;
  s.src = "https://www.googletagmanager.com/gtag/js?id=" + MEASUREMENT_ID;
  document.head.appendChild(s);
  window.dataLayer = window.dataLayer || [];
  function gtag() { dataLayer.push(arguments); }
  window.gtag = gtag;
  gtag("js", new Date());
  gtag("config", MEASUREMENT_ID);

  var isActivity = /^\/activity\/?/.test(location.pathname);

  // ---- 画面に1秒以上表示された項目・投稿を記録（1回の表示につき各1回） ----
  function watch(targets, eventName, paramsOf) {
    if (!("IntersectionObserver" in window)) return;
    var timers = new Map(), sent = new Set();
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        var el = e.target;
        if (sent.has(el)) return;
        // 高い要素は全体が入りきらないので「画面の半分以上を占める」でも表示とみなす
        var h = e.intersectionRect.height;
        var visible = e.isIntersecting &&
          (e.intersectionRatio >= 0.5 || h >= window.innerHeight * 0.5);
        if (visible && !timers.has(el)) {
          timers.set(el, setTimeout(function () {
            sent.add(el); timers.delete(el); io.unobserve(el);
            gtag("event", eventName, paramsOf(el));
          }, 1000));
        } else if (!visible && timers.has(el)) {
          clearTimeout(timers.get(el)); timers.delete(el);
        }
      });
    }, { threshold: [0, 0.25, 0.5, 0.75, 1] });
    targets.forEach(function (el) { io.observe(el); });
  }

  function start() {
    if (isActivity) {
      watch(Array.prototype.slice.call(document.querySelectorAll("article[id]")), "post_view", function (el) {
        var t = el.querySelector("h2");
        return { post_id: el.id.replace(/^p/, ""), post_title: t ? t.textContent.trim().slice(0, 100) : "" };
      });
    } else {
      var secs = Array.prototype.slice.call(document.querySelectorAll("main section"))
        .filter(function (el) { return !el.hidden && (el.id || el.classList.contains("hero")); });
      watch(secs, "section_view", function (el) { return { section: el.id || "hero" }; });
    }
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();

  // ---- リンクのクリック ----
  function where(a) {
    var sec = a.closest("section[id], article[id], header, footer");
    if (!sec) return "";
    if (sec.tagName === "ARTICLE") return "activity_post";
    return sec.id || sec.tagName.toLowerCase();
  }
  document.addEventListener("click", function (ev) {
    var a = ev.target.closest && ev.target.closest("a[href]");
    if (!a) return;
    var href = a.getAttribute("href"), url;
    try { url = new URL(href, location.href); } catch (e) { return; }
    var host = url.hostname.replace(/^www\./, ""), loc = where(a);

    var fly = url.pathname.match(/\/img\/flyer\/flyer-(front|back)\.jpg$/);
    if (fly) {
      gtag("event", "flyer_open", { side: fly[1] === "front" ? "表面" : "裏面", location: loc });
    } else if (url.protocol === "mailto:") {
      gtag("event", "mail_click", { location: loc });
    } else if (a.classList.contains("src")) {
      gtag("event", "source_click", { platform: platformOf(host), link_text: a.textContent.trim().slice(0, 40) });
    } else if (/^(x\.com|twitter\.com|instagram\.com|threads\.com|threads\.net)$/.test(host)) {
      if (a.classList.contains("tag")) return; // 本文中のハッシュタグは数えない
      gtag("event", "sns_click", { platform: platformOf(host), location: loc });
    } else if (url.hostname === location.hostname && /^\/activity\/?$/.test(url.pathname) && !isActivity) {
      gtag("event", "activity_click", { post_id: url.hash.replace(/^#p/, "") || "一覧", location: loc });
    }
  });
  function platformOf(host) {
    if (/x\.com|twitter\.com/.test(host)) return "X";
    if (/instagram\.com/.test(host)) return "Instagram";
    if (/threads\./.test(host)) return "Threads";
    return host;
  }
})();
