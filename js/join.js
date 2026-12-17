// サポーター募集ページ（/join/）のフォーム
// 入力内容を Google Apps Script に送り、スプレッドシート「アンケート集計」に1行追加します。
// セキュリティ設定（Content-Security-Policy）でページ内の <script> を禁止しているため、ここに置いています。
(function () {
  // ▼ Apps Script を「ウェブアプリ」として公開したときの URL（…/exec）を入れる
  var ENDPOINT = '';

  var y = document.getElementById('y');
  if (y) y.textContent = new Date().getFullYear();

  var AREA = ['深川北部（森下・清澄・白河・住吉・猿江など）', '深川南部（門前仲町・木場・東陽・越中島など）', '城東北部（亀戸・大島）', '城東南部（北砂・南砂・東砂）', '臨海部（豊洲・東雲・有明・辰巳・潮見など）', 'その他'];
  var AGE = ['20代以下', '30代', '40代', '50代', '60代', '70代以上'];
  var CONTACT = ['電話', 'ショートメール', 'メール', 'LINE'];
  var CTIME = ['平日昼', '平日夜', '土日'];
  // 並びはスプレッドシートの J〜Q 列と同じ
  var HELP = ['駅前での旗見せ・ビラ配り', 'ポスター貼り・チラシのポスティング', '街宣車の運転（区内の地理に詳しい）', '集会・イベントの運営（受付・設営・撮影など）', 'SNSでの発信・拡散', 'ご家族・ご友人・知人の紹介', 'タウンミーティング・意見交換会・お茶会への参加', 'まずはメールやLINEで活動の案内を受け取る'];
  var DAYS = ['平日', '土', '日・祝'];
  var HOURS = ['朝 7:00〜9:00頃', '日中', '夕方 17:00〜19:00頃'];
  var SKILLS = [
    ['発信・制作', ['SNS運用（X・Instagram・TikTok・YouTubeなど）', '写真撮影', '動画撮影・編集', 'チラシ・画像のデザイン', '文章作成・校正', 'ホームページ作成']],
    ['事務・実務', ['パソコン（Word・Excel）', 'データ入力・名簿管理', '経理・会計', '電話応対', '司会・人前で話すこと', 'イベントの企画・運営']],
    ['専門知識・資格', ['法律', '税務・会計', '医療・介護・福祉', '教育・保育・子育て', '不動産・建築', 'IT・通信', '防災・防犯', '行政・公務員の経験'], '外国語'],
    ['地域とのつながり', ['町会・自治会', 'PTA・学校関係', '商店会・商工団体', 'マンション管理組合', '趣味・スポーツのサークル'], 'その他の団体'],
    ['ご提供いただけるもの', ['車での送迎・運搬', 'ポスター掲示場所（ご自宅・店舗の壁など）', '集会に使える場所'], 'その他']
  ];
  var THEMES = [['公平', '税金は、まじめに納める区民のために'], ['命', 'データセンターや自転車の危険にルールで備える'], ['暮らし', '住民の合意なき建設は許さない']];

  function $(id) { return document.getElementById(id); }
  function esc(s) { return String(s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  function chip(name, v, type) {
    return '<label class="chip"><input type="' + (type || 'checkbox') + '" name="' + name + '" value="' + esc(v) + '"><span>' + esc(v) + '</span></label>';
  }
  function chips(id, list, type) { $(id).innerHTML = list.map(function (v) { return chip(id, v, type); }).join(''); }

  chips('area', AREA, 'radio');
  chips('age', AGE, 'radio');
  chips('contact', CONTACT);
  chips('ctime', CTIME);
  chips('days', DAYS);
  chips('hours', HOURS);
  $('help').innerHTML = HELP.map(function (v, i) {
    return '<label class="chip"><input type="checkbox" id="h' + (i + 1) + '"><span>' + esc(v) + '</span></label>';
  }).join('');
  $('skills').innerHTML = SKILLS.map(function (g, i) {
    var n = 's' + (i + 1);
    var other = g[2] ? '<span class="other">' + chip(n, g[2]) + '<input type="text" data-other="' + n + '" aria-label="' + esc(g[2]) + 'の内容"></span>' : '';
    return '<div class="field"><span class="lbl">' + esc(g[0]) + '</span><div class="chips">' +
      g[1].map(function (v) { return chip(n, v); }).join('') + other + '</div></div>';
  }).join('');
  $('themes').innerHTML = THEMES.map(function (t) {
    return '<label class="theme"><input type="checkbox" name="themes" value="守ろう！' + t[0] + '"><span><i>守ろう！<b>' + t[0] + '</b></i>' + esc(t[1]) + '</span></label>';
  }).join('');

  // 選んだ内容に合わせて詳細欄を開く
  function sync() {
    $('streetDetail').hidden = !$('h1').checked;
    $('postingDetail').hidden = !$('h2').checked;
  }
  $('h1').addEventListener('change', sync);
  $('h2').addEventListener('change', sync);

  // 「外国語」などの欄に書いたら、そのチェックを自動で入れる
  document.addEventListener('input', function (e) {
    var o = e.target.getAttribute('data-other');
    if (o && e.target.value.trim()) {
      var c = e.target.parentNode.querySelector('input[type=checkbox]');
      if (c) c.checked = true;
    }
  });

  function val(id) { return $(id).value.trim(); }
  function picked(name, sep) {
    return Array.prototype.map.call(document.querySelectorAll('input[name="' + name + '"]:checked'), function (c) {
      var box = c.closest('.other');
      var t = box ? box.querySelector('input[type=text]').value.trim() : '';
      return t ? c.value + '（' + t + '）' : c.value;
    }).join(sep);
  }

  function collect() {
    var themes = picked('themes', '、');
    if (val('themeOther')) themes = (themes ? themes + '、' : '') + 'その他（' + val('themeOther') + '）';
    var d = {
      source: 'Web',
      website: val('website'),
      name: val('name'), kana: val('kana'), phone: val('phone'), email: val('email'), x: val('x'),
      area: picked('area', ''), age: picked('age', ''),
      contact: picked('contact', '・'), contactTime: picked('ctime', '・'),
      stations: $('h1').checked ? val('stations') : '',
      days: $('h1').checked ? picked('days', '・') : '',
      hours: $('h1').checked ? picked('hours', '・') : '',
      posting: $('h2').checked ? val('posting') : '',
      skill: val('skill'), themes: themes, voice: $('voice').value.trim(),
      posterNum: val('posterNum'), posterAddr: val('posterAddr') ? '江東区' + val('posterAddr') : '',
      flyerNum: val('flyerNum')
    };
    for (var i = 1; i <= 8; i++) d['h' + i] = $('h' + i).checked;
    for (var j = 1; j <= 5; j++) d['s' + j] = picked('s' + j, '、');
    return d;
  }

  function msg(t, err) { $('msg').textContent = t; $('msg').className = 'msg' + (err ? ' err' : ''); }

  $('join').addEventListener('submit', function (e) {
    e.preventDefault();
    var d = collect();
    if (!d.name) { msg('お名前をご記入ください', true); $('name').focus(); return; }
    if (!d.phone && !d.email) { msg('携帯番号かメールアドレスのどちらかをご記入ください', true); $('phone').focus(); return; }
    if (d.email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(d.email)) { msg('メールアドレスの形をご確認ください', true); $('email').focus(); return; }
    if (!$('agree').checked) { msg('個人情報の取り扱いへの同意をお願いします', true); $('agree').focus(); return; }
    // 手元（localhost）で開いたときは送らずに、送る内容をブラウザのコンソールに出して完了画面まで進める
    var local = /^(localhost|127\.0\.0\.1)$/.test(location.hostname);
    if (local && !ENDPOINT) {
      console.log('[ローカル確認] 送信される内容', d);
      $('join').hidden = true; $('done').hidden = false;
      $('done').querySelector('p').textContent = 'ローカル確認モードのため、実際には送信していません（送る内容はブラウザのコンソールに出しています）。';
      return;
    }
    if (!ENDPOINT) { msg('ただいま準備中のため送信できません。お手数ですがメールでご連絡ください。', true); return; }

    $('send').disabled = true;
    msg('送信しています…');
    // Apps Script は別のドメインなので、返事は読まずに送るだけにする（no-cors）
    fetch(ENDPOINT, { method: 'POST', mode: 'no-cors', headers: { 'Content-Type': 'text/plain;charset=utf-8' }, body: JSON.stringify(d) })
      .then(function () {
        if (window.gtag) window.gtag('event', 'join_submit');
        $('join').hidden = true;
        $('done').hidden = false;
        window.scrollTo({ top: $('done').offsetTop - 20, behavior: 'smooth' });
      })
      .catch(function () {
        $('send').disabled = false;
        msg('送信できませんでした。通信状況をご確認のうえ、もう一度お試しください。', true);
      });
  });

  $('again').addEventListener('click', function () {
    $('join').reset(); sync(); msg(''); $('send').disabled = false;
    $('done').hidden = true; $('join').hidden = false;
    window.scrollTo({ top: 0, behavior: 'smooth' });
  });
})();
