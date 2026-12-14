// トップページの動き（年の表示・スクロールでヘッダーを変える・項目のふわっと表示）
// セキュリティ設定（Content-Security-Policy）でページ内の <script> を禁止しているため、ここに置いています。
(function () {
  var y = document.getElementById('y');
  if (y) y.textContent = new Date().getFullYear();
  var hdr = document.getElementById('hdr');
  if (hdr) {
    var onScroll = function () { hdr.classList.toggle('scrolled', window.scrollY > 40); };
    window.addEventListener('scroll', onScroll, { passive: true }); onScroll();
  }
  var els = document.querySelectorAll('.reveal');
  if (!('IntersectionObserver' in window)) { els.forEach(function (el) { el.classList.add('in'); }); return; }
  var io = new IntersectionObserver(function (es) {
    es.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); } });
  }, { threshold: .15 });
  els.forEach(function (el) { io.observe(el); });
})();
