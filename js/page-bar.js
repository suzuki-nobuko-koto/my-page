// 上に固定した帯の動き（活動報告ページ）。
// いちばん上では透明、下へ進むと白い帯に変わる（トップページと同じ）。大きな見出しが帯に隠れたら、帯の中にページ名を出す。
(function () {
  var bar = document.getElementById('bar'), h1 = document.querySelector('h1');
  if (!bar || !h1) return;
  function update() {
    bar.classList.toggle('scrolled', window.scrollY > 40);
    bar.classList.toggle('titled', h1.getBoundingClientRect().bottom < bar.offsetHeight + 8);
  }
  window.addEventListener('scroll', update, { passive: true });
  window.addEventListener('resize', update);
  window.addEventListener('load', update);
  update();
})();
