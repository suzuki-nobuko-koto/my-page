// 埋め込んだ X の投稿の高さを、中身に合わせる。
// X の埋め込みページが知らせてくる高さを使う（届かないときは CSS の高さのまま。枠の中でスクロールできる）。
(function () {
  window.addEventListener('message', function (e) {
    if (e.origin !== 'https://platform.twitter.com') return;
    var d = e.data && e.data['twttr.embed'];
    if (!d || d.method !== 'twttr.private.resize' || !d.params || !d.params[0]) return;
    var h = Number(d.params[0].height);
    if (!(h > 100 && h < 3000)) return;
    document.querySelectorAll('iframe.x-embed').forEach(function (f) {
      if (f.contentWindow === e.source) f.style.height = Math.ceil(h) + 'px';
    });
  });
})();
