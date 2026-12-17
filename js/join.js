// サポーター募集ページ（/join/）のフォーム
// 入力内容を Google Apps Script に送り、スプレッドシートの「回答一覧」シートに1行追加します。
// セキュリティ設定（Content-Security-Policy）でページ内の <script> を禁止しているため、ここに置いています。
(function () {
  // ▼ Apps Script を「ウェブアプリ」として公開したときの URL（…/exec）を入れる
  var ENDPOINT = 'https://script.google.com/macros/s/AKfycbxCiUhxaEUgR25hp-ESuKo16QVX_WMvxzp16dXhDWGvJE1GJCrBz56WmYRyrP0VOMuC/exec';

  var y = document.getElementById('y');
  if (y) y.textContent = new Date().getFullYear();

  // ---- 選択肢 ----
  // 町名は江東区の全46町名（区公式「江東区の町名と読み方」より）を、アンケートの5エリアに振り分けたもの
  var AREAS = [
    ['深川北部', '森下・清澄・白河・住吉・猿江など', ['森下', '常盤', '新大橋', '高橋', '白河', '清澄', '三好', '平野', '深川', '海辺', '扇橋', '石島', '千田', '千石', '猿江', '住吉', '毛利']],
    ['深川南部', '門前仲町・木場・東陽・越中島など', ['門前仲町', '富岡', '永代', '佐賀', '福住', '冬木', '牡丹', '古石場', '越中島', '木場', '東陽', '塩浜', '枝川']],
    ['城東北部', '亀戸・大島', ['亀戸', '大島']],
    ['城東南部', '北砂・南砂・東砂・新砂', ['北砂', '南砂', '東砂', '新砂']],
    ['臨海部', '豊洲・東雲・有明・辰巳・潮見など', ['豊洲', '東雲', '有明', '辰巳', '潮見', '青海', '新木場', '夢の島', '若洲', '海の森']]
  ];
  // 区内の駅（エリア順）
  var STATIONS = ['森下', '清澄白河', '住吉', '西大島', '大島', '東大島', '亀戸', '亀戸水神', '門前仲町', '木場', '東陽町', '南砂町', '越中島', '潮見', '新木場', '豊洲', '新豊洲', '市場前', '辰巳', '東雲', '有明', '有明テニスの森', '国際展示場', '東京ビッグサイト', '東京テレポート', '青海', 'テレコムセンター'];
  var AGE = ['20代以下', '30代', '40代', '50代', '60代', '70代以上'];
  var CONTACT = ['電話', 'ショートメール', 'メール', 'LINE'];
  var CTIME = ['平日昼', '平日夜', '土日'];
  var DAYS = ['平日', '土', '日・祝'];
  var HOURS = ['朝 7:00〜9:00頃', '日中', '夕方 17:00〜19:00頃'];
  // 数字はスプレッドシートの列（1=J列 … 8=Q列）
  var HELP = [
    ['街頭・地域での活動', [[1, '駅前での旗見せ・ビラ配り', 'street'], [2, 'ポスター貼り・チラシのポスティング', 'posting'], [3, '街宣車の運転（区内の地理に詳しい方）']]],
    ['集会・イベント', [[4, '集会・イベントの運営（受付・設営・撮影など）'], [7, 'タウンミーティング・意見交換会・お茶会への参加']]],
    ['発信・つながり', [[5, 'SNSでの発信・拡散'], [6, 'ご家族・ご友人・知人の紹介']]],
    ['まずは活動の案内を受け取る', null, 8, 'メールやLINEで活動の案内・近況をお届けします']
  ];
  // 文字列はそのまま選ぶ項目。[名前, [中身]] は選ぶと中身が開く項目（3つ目があれば自由記入欄も付く）。
  // [名前, '例'] は選ぶと記入欄が開く項目。分野の3つ目は、分野の中に付く自由記入欄の見出し
  var SKILLS = [
    ['発信・制作', [['SNS運用', ['X', 'Instagram', 'TikTok', 'YouTube', 'Facebook', 'LINE', 'Threads']], '写真撮影', '動画撮影・編集', 'チラシ・画像のデザイン', '文章作成・校正', 'ホームページ作成']],
    ['事務・実務', [['パソコン', ['Word', 'Excel', 'PowerPoint', 'Googleドキュメント・スプレッドシート'], 'その他のソフト・ツール'], 'データ入力・名簿管理', '経理・会計', '電話応対', '司会・人前で話すこと', 'イベントの企画・運営']],
    ['専門知識・資格', ['法律', '税務・会計', '医療・介護・福祉', '教育・保育・子育て', '不動産・建築', 'IT・通信', '防災・防犯', '行政・公務員の経験', ['外国語', '例：英語、中国語']], 'その他の専門知識・資格'],
    ['地域とのつながり', ['町会・自治会', 'PTA・学校関係', '商店会・商工団体', 'マンション管理組合', '趣味・スポーツのサークル', ['その他の団体', '団体名']]],
    ['ご提供いただけるもの', ['車での送迎・運搬', ['ポスター掲示場所', ['ご自宅（壁・塀・窓など）', '店舗・事務所', '駐車場・空き地']], '集会に使える場所', ['その他', 'ご提供いただけるもの']]]
  ];
  var THEMES = [['公平', '税金は、まじめに納める区民のために'], ['命', 'データセンターや自転車の危険にルールで備える'], ['暮らし', '住民の合意なき建設は許さない']];

  // ---- 部品 ----
  function $(id) { return document.getElementById(id); }
  function esc(s) { return String(s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  function chip(name, v, type, attrs, label) {
    return '<label class="chip"><input type="' + (type || 'checkbox') + '" name="' + name + '" value="' + esc(v) + '"' + (attrs || '') + '><span>' + (label || esc(v)) + '</span></label>';
  }
  function list(name, items, type) { return items.map(function (v) { return chip(name, v, type); }).join(''); }
  function chips(name, items, type) { return '<div class="chips">' + list(name, items, type) + '</div>'; }
  // 大項目（チェックすると、その下の .sub が開く）
  function grp(name, v, type, label, subHtml, attrs) {
    return '<div class="grp' + (subHtml ? '' : ' flat') + '">' + chip(name, v, type, (attrs || '') + (subHtml ? ' data-open' : ''), label) +
      (subHtml ? '<div class="sub" hidden>' + subHtml + '</div>' : '') + '</div>';
  }
  // 自由記入欄（任意）
  function free(label, id) {
    return '<div class="field"><label class="lbl"' + (id ? ' for="' + id + '"' : '') + '>' + esc(label) + '<span class="opt">自由記入</span></label><input type="text"' + (id ? ' id="' + id + '"' : '') + ' aria-label="' + esc(label) + '"></div>';
  }
  function big(t, note) { return '<em>' + esc(t) + (note ? '<small>' + esc(note) + '</small>' : '') + '</em>'; }

  // ---- 描画 ----
  $('area').innerHTML = AREAS.map(function (a, i) {
    return grp('area', a[0], 'radio', big(a[0], a[1]), '<span class="cap">町名（任意）</span>' + chips('town-' + i, a[2], 'radio'));
  }).join('') + grp('area', 'その他', 'radio', big('その他', '江東区外など'), '<input type="text" id="areaOther" placeholder="例：墨田区、中央区" aria-label="お住まいの地域">');
  $('age').innerHTML = list('age', AGE, 'radio');
  $('contact').innerHTML = list('contact', CONTACT);
  $('ctime').innerHTML = list('ctime', CTIME);

  var DETAIL = {
    street: '<span class="cap">ご協力いただける駅（いくつでも）</span>' + chips('station', STATIONS) +
      '<div class="field"><label class="lbl" for="stationOther">その他の駅</label><input type="text" id="stationOther"></div>' +
      '<div class="field"><span class="lbl">曜日</span>' + chips('days', DAYS) + '</div>' +
      '<div class="field"><span class="lbl">時間</span>' + chips('hours', HOURS) + '</div>',
    posting: '<span class="cap">ポスティングできる地域（エリアを選ぶと町名も選べます）</span><div class="groups">' + AREAS.map(function (a, i) {
      return grp('post', a[0], 'checkbox', big(a[0], a[1]), '<span class="cap">町名（任意・いくつでも）</span>' + chips('post-' + i, a[2]));
    }).join('') + '</div>'
  };
  $('help').innerHTML = HELP.map(function (g, i) {
    if (!g[1]) return grp('help', g[0], 'checkbox', big(g[0], g[3]), '', ' data-h="' + g[2] + '"');
    var sub = '<span class="cap">具体的な内容（いくつでも）</span><div class="groups">' + g[1].map(function (it) {
      return it[2] ? grp('help-' + i, it[1], 'checkbox', esc(it[1]), DETAIL[it[2]], ' data-h="' + it[0] + '"')
        : '<div class="grp flat">' + chip('help-' + i, it[1], 'checkbox', ' data-h="' + it[0] + '"') + '</div>';
    }).join('') + '</div>';
    return grp('help', g[0], 'checkbox', esc(g[0]), sub);
  }).join('');

  $('skills').innerHTML = SKILLS.map(function (g, i) {
    var n = 's' + (i + 1);
    var plain = g[1].filter(function (it) { return typeof it === 'string'; });
    var deep = g[1].filter(function (it) { return typeof it !== 'string'; }).map(function (it, k) {
      var inner = typeof it[1] === 'string'
        ? '<input type="text" placeholder="' + esc(it[1]) + '" aria-label="' + esc(it[0]) + 'の内容">'
        : '<span class="cap">当てはまるもの（いくつでも）</span>' + chips(n + '-' + k, it[1]) + (it[2] ? free(it[2]) : '');
      return grp(n, it[0], 'checkbox', esc(it[0]), inner);
    }).join('');
    var sub = '<span class="cap">当てはまるもの（いくつでも）</span>' + chips(n, plain) + (deep ? '<div class="groups">' + deep + '</div>' : '') +
      (g[2] ? free(g[2], n + '-free') : '');
    return grp('skill', g[0], 'checkbox', esc(g[0]), sub);
  }).join('');

  $('themes').innerHTML = THEMES.map(function (t) {
    return '<label class="theme"><input type="checkbox" name="themes" value="守ろう！' + t[0] + '"><span><i>守ろう！<b>' + t[0] + '</b></i>' + esc(t[1]) + '</span></label>';
  }).join('');

  // ---- 開閉 ----
  function sync() {
    document.querySelectorAll('input[data-open]').forEach(function (c) {
      c.closest('.grp').querySelector('.sub').hidden = !c.checked;
    });
  }
  document.addEventListener('change', function (e) {
    if (e.target.matches('input[data-open], input[type=radio]')) sync();
  });

  // ---- 集計 ----
  // 全角の数字・記号を半角に（党員番号・電話番号用）
  function half(v) { return v.replace(/[０-９－（）]/g, function (c) { return String.fromCharCode(c.charCodeAt(0) - 0xFEE0); }).replace(/[ー―‐]/g, '-'); }
  function val(id) { var el = $(id); return el ? el.value.trim() : ''; }
  function on(el) { return !!(el && el.checked && !el.closest('.sub[hidden]')); } // 閉じている項目の中は数えない
  // 選ばれた値。中身が開く項目は「SNS運用（X・Instagram）」「外国語（英語）」の形にする
  function picked(name, sep) {
    return Array.prototype.filter.call(document.querySelectorAll('input[name="' + name + '"]'), on).map(function (c) {
      if (!c.hasAttribute('data-open') || name === 'area' || name === 'post' || /^help/.test(name)) return c.value;
      var sub = c.closest('.grp').querySelector('.sub');
      var kids = Array.prototype.filter.call(sub.querySelectorAll('input[type=checkbox]'), on).map(function (k) { return k.value; });
      var txt = sub.querySelector('input[type=text]');
      var t = kids.concat(txt && txt.value.trim() ? [txt.value.trim()] : []).join('・');
      return t ? c.value + '（' + t + '）' : c.value;
    }).join(sep);
  }
  function hcheck(n) { return on(document.querySelector('input[data-h="' + n + '"]')); }

  function collect() {
    var area = picked('area', '');
    var ai = AREAS.map(function (a) { return a[0]; }).indexOf(area);
    if (ai >= 0) { var town = picked('town-' + ai, ''); if (town) area += '（' + town + '）'; }
    if (area === 'その他' && val('areaOther')) area = 'その他（' + val('areaOther') + '）';

    var street = hcheck(1), posting = hcheck(2);
    var stations = street ? [picked('station', '、'), val('stationOther')].filter(Boolean).join('、') : '';
    var post = posting ? AREAS.map(function (a, i) {
      if (!on(document.querySelector('input[name="post"][value="' + a[0] + '"]'))) return '';
      var t = picked('post-' + i, '、');
      return t ? a[0] + '（' + t + '）' : a[0];
    }).filter(Boolean).join('、') : '';

    var themes = picked('themes', '、');
    if (val('themeOther')) themes = (themes ? themes + '、' : '') + 'その他（' + val('themeOther') + '）';

    var d = {
      source: 'Web', website: val('website'),
      name: val('name'), kana: val('kana'), member: half(val('member')), phone: half(val('phone')), email: val('email'), x: val('x'),
      area: area, age: picked('age', ''),
      contact: picked('contact', '・'), contactTime: picked('ctime', '・'),
      stations: stations, days: street ? picked('days', '・') : '', hours: street ? picked('hours', '・') : '',
      posting: post, skill: val('skill'), themes: themes, voice: $('voice').value.trim(),
      posterNum: val('posterNum'), posterAddr: val('posterAddr') ? '江東区' + val('posterAddr') : '',
      flyerNum: val('flyerNum')
    };
    for (var i = 1; i <= 8; i++) d['h' + i] = hcheck(i);
    for (var j = 1; j <= 5; j++) {
      var fe = $('s' + j + '-free');
      var f = fe && !fe.closest('.sub[hidden]') ? fe.value.trim() : ''; // 閉じている分野の記入は数えない
      d['s' + j] = [picked('s' + j, '、'), f ? 'その他（' + f + '）' : ''].filter(Boolean).join('、');
    }
    return d;
  }

  // 大項目を選んだのに、中身を1つも選んでいないもの（すべて）
  function emptyGroups() {
    return Array.prototype.filter.call(document.querySelectorAll('#help > .grp > .chip input[data-open], #skills > .grp > .chip input[data-open]'), function (c) {
      var sub = c.closest('.grp').querySelector('.sub');
      var free = sub.querySelector(':scope > .field > input[type=text]');
      return c.checked && !sub.querySelector('input[type=checkbox]:checked') && !(free && free.value.trim());
    });
  }

  function msg(t, err) { $('msg').textContent = t; $('msg').className = 'msg' + (err ? ' err' : ''); }

  // ---- 入力チェック：まとめて確認し、該当する欄をピンクにして吹き出しで知らせる ----
  // box は色を付ける枠、after は吹き出しを置く位置（その直後に入る）
  function markError(box, after, text) {
    if (box._bubble) return; // 同じ欄に2つ目は出さない
    box.classList.add('has-err');
    var b = document.createElement('p');
    b.className = 'bubble';
    b.setAttribute('role', 'alert');
    b.textContent = text;
    after.insertAdjacentElement('afterend', b);
    box._bubble = b;
  }
  function clearError(box) {
    if (!box || !box.classList.contains('has-err')) return;
    box.classList.remove('has-err');
    if (box._bubble) { box._bubble.remove(); box._bubble = null; }
    if (!document.querySelector('.has-err')) msg('');
  }
  function clearAll() { document.querySelectorAll('.has-err').forEach(clearError); }
  // 直したら、その欄の印を消す
  ['input', 'change'].forEach(function (ev) {
    $('join').addEventListener(ev, function (e) {
      var t = e.target;
      clearError(t.closest('.has-err'));
      if (t.name === 'area') clearError($('area'));
      if (t.id === 'agree') clearError(t.closest('.chip'));
      if (e.target.id === 'phone' || e.target.id === 'email') { clearError($('phone').closest('.field')); clearError($('email').closest('.field')); }
    });
  });
  function fieldOf(id) { return $(id).closest('.field'); }

  function validate(d) {
    var errs = [];
    function add(box, after, text) { markError(box, after, text); errs.push(box); }
    if (!d.name) add(fieldOf('name'), $('name'), 'お名前をご記入ください');
    if (d.member && !/^\d{6}$/.test(d.member)) add(fieldOf('member'), $('member'), '党員番号は数字6桁でご記入ください');
    if (!d.area) add($('area'), $('area'), 'お住まいのエリアを1つ選んでください');
    if (!d.phone && !d.email) {
      add(fieldOf('phone'), $('phone'), '携帯番号かメールアドレスのどちらかをご記入ください');
      add(fieldOf('email'), $('email'), '携帯番号かメールアドレスのどちらかをご記入ください');
    }
    if (d.phone && !/^0\d{9,10}$/.test(d.phone.replace(/[-\s()]/g, ''))) add(fieldOf('phone'), $('phone'), '電話番号の桁数をご確認ください（例：090-1234-5678）');
    if (d.email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(d.email)) add(fieldOf('email'), $('email'), 'メールアドレスの形をご確認ください');
    emptyGroups().forEach(function (c) {
      var g = c.closest('.grp');
      add(g, g.querySelector('.sub'), '「' + c.value + '」の中から、当てはまるものを選んでください');
    });
    if (!$('agree').checked) add($('agree').closest('.chip'), $('agree').closest('.chip'), '個人情報の取り扱いへの同意をお願いします');
    return errs;
  }

  $('join').addEventListener('submit', function (e) {
    e.preventDefault();
    clearAll();
    var d = collect();
    var errs = validate(d);
    if (errs.length) {
      msg('入力内容をご確認ください（' + errs.length + 'か所）', true);
      errs[0].scrollIntoView({ behavior: 'smooth', block: 'center' });
      var f = errs[0].querySelector('input:not([type=hidden])');
      if (f) f.focus({ preventScroll: true });
      return;
    }

    // 手元（localhost）で開いたときは送らずに、送る内容をブラウザのコンソールに出して完了画面まで進める
    if (/^(localhost|127\.0\.0\.1)$/.test(location.hostname) && !ENDPOINT) {
      console.log('[ローカル確認] 送信される内容', d);
      return done('ローカル確認モードのため、実際には送信していません（送る内容はブラウザのコンソールに出しています）。');
    }
    if (!ENDPOINT) return msg('ただいま準備中のため送信できません。お手数ですがメールでご連絡ください。', true);

    saveDraft(); // 送信に失敗しても入力が残るよう、送る前にこの端末へ一時保存する
    $('send').disabled = true;
    msg('送信しています…');
    // Apps Script がスプレッドシートへの書き込みを終えて {ok:true} を返してから、完了を表示する。
    // Content-Type を text/plain にすると事前確認（preflight）なしで送れ、返事も読める。
    var ctrl = window.AbortController ? new AbortController() : null;
    var timer = setTimeout(function () { if (ctrl) ctrl.abort(); }, 30000);
    fetch(ENDPOINT, { method: 'POST', headers: { 'Content-Type': 'text/plain;charset=utf-8' }, body: JSON.stringify(d), signal: ctrl ? ctrl.signal : undefined })
      .then(function (r) { return r.json(); })
      .then(function (res) {
        clearTimeout(timer);
        if (!res || res.ok !== true) throw new Error(res && res.error || 'ng');
        if (window.gtag) window.gtag('event', 'join_submit');
        done();
      })
      .catch(function () {
        clearTimeout(timer);
        $('send').disabled = false;
        msg('登録を完了できませんでした。入力内容はこの端末に一時保存しました（ページを閉じても3日間は残ります）。時間をおいてもう一度お試しいただくか、メールでご連絡ください。', true);
      });
  });

  var doneText = $('done').querySelector('p').innerHTML;
  function done(note) {
    // 登録できたら、一時保存と画面上の入力を消す
    clearDraft();
    $('join').reset(); sync(); $('restore').hidden = true; $('send').disabled = false;
    $('done').querySelector('p').innerHTML = note ? esc(note) : doneText;
    $('join').hidden = true;
    $('done').hidden = false;
    msg('');
    window.scrollTo({ top: $('done').offsetTop - 20, behavior: 'smooth' });
  }

  // ---- 一時保存（送信できなかったときだけ使う） ----
  // 生成される入力欄の並びは毎回同じなので、並び順で値を保存する。同意のチェックと迷惑投稿よけの欄は保存しない
  var DRAFT_KEY = 'nobuko-join-draft-v1';
  var DRAFT_DAYS = 3;
  function fields() {
    return Array.prototype.filter.call($('join').querySelectorAll('input, textarea'), function (el) { return el.id !== 'agree' && el.id !== 'website'; });
  }
  function saveDraft() {
    try {
      var els = fields();
      var v = els.map(function (el) { return el.type === 'checkbox' || el.type === 'radio' ? el.checked : el.value; });
      localStorage.setItem(DRAFT_KEY, JSON.stringify({ t: Date.now(), n: els.length, v: v }));
    } catch (e) { /* 保存できない環境では何もしない */ }
  }
  function clearDraft() { try { localStorage.removeItem(DRAFT_KEY); } catch (e) { /* 同上 */ } }
  function loadDraft() {
    try {
      var o = JSON.parse(localStorage.getItem(DRAFT_KEY) || 'null');
      if (!o) return false;
      var els = fields();
      if (o.n !== els.length || Date.now() - o.t > DRAFT_DAYS * 864e5) { clearDraft(); return false; } // 古い・形が変わった保存は捨てる
      els.forEach(function (el, i) {
        if (el.type === 'checkbox' || el.type === 'radio') el.checked = o.v[i] === true;
        else el.value = typeof o.v[i] === 'string' ? o.v[i] : '';
      });
      sync();
      return true;
    } catch (e) { clearDraft(); return false; }
  }
  if (loadDraft()) {
    $('restore').hidden = false;
    // ブラウザが前のスクロール位置に戻すと、お知らせが見えないため
    if ('scrollRestoration' in history) history.scrollRestoration = 'manual';
    window.addEventListener('load', function () { $('restore').scrollIntoView({ block: 'center' }); });
  }
  $('discard').addEventListener('click', function () {
    clearDraft(); $('join').reset(); sync(); clearAll(); msg('');
    $('restore').hidden = true;
  });

  $('again').addEventListener('click', function () {
    $('join').reset(); sync(); msg(''); $('send').disabled = false;
    $('done').hidden = true; $('join').hidden = false;
    window.scrollTo({ top: 0, behavior: 'smooth' });
  });
})();
