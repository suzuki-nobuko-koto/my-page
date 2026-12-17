// 活動報告のミニカレンダー。
// ページに載っている記事（article と、その中の time）から投稿日を読み取って作るので、記事を足せば自動で反映される。
// 印のある日を押すと、その日のいちばん新しい記事へ移動する。JavaScript が動かないときは表示しない。
(function () {
  var box = document.getElementById('calendar');
  if (!box) return;
  var days = {};                                   // "2026-12-17" → { id: 先頭の記事, n: 件数 }
  document.querySelectorAll('main article[id]').forEach(function (a) {
    var t = a.querySelector('time[datetime]');
    if (!t) return;
    var d = t.getAttribute('datetime').slice(0, 10);   // 日本時間の日付がそのまま入っている
    if (days[d]) days[d].n++; else days[d] = { id: a.id, n: 1 };
  });
  var keys = Object.keys(days).sort();
  if (!keys.length) return;

  function monthOf(d) { return Number(d.slice(0, 4)) * 12 + Number(d.slice(5, 7)) - 1; }
  function pad(n) { return (n < 10 ? '0' : '') + n; }
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  var first = monthOf(keys[0]), last = monthOf(keys[keys.length - 1]), cur = last;
  var today = new Date(Date.now() + 9 * 3600e3).toISOString().slice(0, 10);

  var inner = el('div', 'cal-in'), head = el('div', 'cal-head');
  var prev = el('button', 'cal-nav', '‹'), next = el('button', 'cal-nav', '›'), title = el('h2', 'cal-title');
  prev.type = next.type = 'button';
  prev.setAttribute('aria-label', '前の月');
  next.setAttribute('aria-label', '次の月');
  title.setAttribute('aria-live', 'polite');
  head.append(prev, title, next);

  var table = el('table', 'cal-table'), thead = el('thead'), tr = el('tr'), body = el('tbody');
  '日月火水木金土'.split('').forEach(function (w) {
    var th = el('th', '', w); th.scope = 'col'; tr.append(th);
  });
  thead.append(tr); table.append(thead, body);
  inner.append(head, table, el('p', 'cal-note', '色の付いた日を押すと記事へ移動します。赤い数字は件数です。'));
  box.append(inner);

  function draw() {
    var y = Math.floor(cur / 12), m = cur % 12;
    title.textContent = y + '年' + (m + 1) + '月';
    prev.disabled = cur <= first;
    next.disabled = cur >= last;
    body.textContent = '';
    var start = new Date(Date.UTC(y, m, 1)).getUTCDay(), count = new Date(Date.UTC(y, m + 1, 0)).getUTCDate();
    for (var i = 0, cells = Math.ceil((start + count) / 7) * 7; i < cells; i++) {
      if (i % 7 === 0) { tr = el('tr'); body.append(tr); }
      var td = el('td'), n = i - start + 1;
      if (n >= 1 && n <= count) {
        var key = y + '-' + pad(m + 1) + '-' + pad(n), hit = days[key];
        var c = el(hit ? 'a' : 'span', hit ? 'cal-hit' : '', n);
        if (hit) {
          c.href = '#' + hit.id;
          c.setAttribute('aria-label', (m + 1) + '月' + n + '日の記事へ（' + hit.n + '件）');
          if (hit.n > 1) c.append(el('i', '', hit.n));
        }
        if (key === today) { c.classList.add('cal-today'); c.setAttribute('aria-current', 'date'); }
        td.append(c);
      }
      tr.append(td);
    }
  }
  prev.addEventListener('click', function () { if (cur > first) { cur--; draw(); } });
  next.addEventListener('click', function () { if (cur < last) { cur++; draw(); } });

  // 記事を指定して開いたとき（トップページの一覧など）は、その記事の月を出す
  function syncToHash() {
    var a = location.hash.length > 1 && document.getElementById(decodeURIComponent(location.hash.slice(1)));
    var t = a && a.tagName === 'ARTICLE' && a.querySelector('time[datetime]');
    if (t) cur = monthOf(t.getAttribute('datetime'));
  }
  syncToHash();
  draw();
  box.hidden = false;
  window.addEventListener('hashchange', function () { syncToHash(); draw(); });

  // カレンダーが画面の外に出たら、戻るためのボタンを出す（広い画面では横に固定されるので不要。CSS で隠す）
  var fab = document.getElementById('cal-fab');
  if (fab && 'IntersectionObserver' in window) {
    new IntersectionObserver(function (es) {
      var e = es[es.length - 1];
      fab.hidden = e.isIntersecting || e.boundingClientRect.top > 0;
    }).observe(inner);
    fab.addEventListener('click', function (e) {
      e.preventDefault();
      box.scrollIntoView();
      box.focus({ preventScroll: true });
    });
  }
})();
