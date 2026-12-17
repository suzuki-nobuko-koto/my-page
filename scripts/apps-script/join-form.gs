/**
 * サポーター募集ページ（https://www.nobuko.link/join/）の受け口
 *
 * 置き場所：スプレッドシート「アンケート集計」の［拡張機能］→［Apps Script］にこのファイルの中身を貼り付ける。
 * 公開方法：［デプロイ］→［新しいデプロイ］→ 種類「ウェブアプリ」
 *           実行ユーザー「自分」／アクセスできるユーザー「全員」
 *           表示された …/exec の URL を js/join.js の ENDPOINT に入れる。
 * 書き換えたとき：［デプロイを管理］→ 鉛筆 →「新バージョン」で更新すると URL は変わらない。
 *
 * 書き込み先はスプレッドシートの「回答一覧」シート。
 * 列の並びは会場の紙アンケートを手入力している A〜AF 列と同じ。AG=受付日時、AH=受付方法（Web）、AI=党員番号。
 * このファイルは .assetsignore の scripts/ に含まれるので、サイトには公開されない。
 */

// 書き込み先：一番左にあった「回答一覧」シート。名前ではなくシートID（URL末尾の gid=0）で探すので、
// シート名を変えたり並べ替えたりしても送信は止まらない。
const SHEET_ID = 0;

// 返事は JSON。ページは {ok:true} を受け取ってから「受け付けました」を表示する
function doPost(e) {
  try {
    return json(save(JSON.parse(e.postData.contents)));
  } catch (err) {
    console.error(err);
    return json({ ok: false, error: 'server' });
  }
}

function save(d) {
  const t = v => String(v == null ? '' : v).trim().slice(0, 2000);
  // 迷惑投稿よけ（人には見えない欄に入力があれば捨てる）と最低限の確認
  if (t(d.website)) return { ok: true }; // ボットには成功したように見せて、記録はしない
  if (!t(d.name) || (!t(d.phone) && !t(d.email))) return { ok: false, error: 'invalid' };

  // 先頭が = + - @ の文字はスプレッドシートで数式として扱われないよう、文字として入れる
  const cell = v => (/^[=+\-@]/.test(t(v)) ? "'" + t(v) : t(v));
  const text = v => (t(v) ? "'" + t(v) : ''); // 電話番号・枚数を数値に変換させない
  const mark = b => (b === true ? '⚪︎' : '');
  const x = t(d.x).replace(/^@+/, '');

  const row = [
    cell(d.name), cell(d.kana), text(d.phone), cell(d.area), cell(d.email), x ? "'@" + x : '', cell(d.age),
    cell(d.contact), cell(d.contactTime),
    mark(d.h1), mark(d.h2), mark(d.h3), mark(d.h4), mark(d.h5), mark(d.h6), mark(d.h7), mark(d.h8),
    cell(d.stations), cell(d.days), cell(d.hours), cell(d.posting),
    cell(d.s1), cell(d.s2), cell(d.s3), cell(d.s4), cell(d.s5), cell(d.skill),
    cell(d.themes), cell(d.voice), text(d.posterNum), cell(d.posterAddr), text(d.flyerNum),
    new Date(), d.source === 'Web' ? 'Web' : '会場',
    /^\d{6}$/.test(t(d.member)) ? "'" + t(d.member) : ''
  ];

  const lock = LockService.getScriptLock();
  lock.waitLock(20000);
  try {
    const sh = SpreadsheetApp.getActiveSpreadsheet().getSheets().find(s => s.getSheetId() === SHEET_ID);
    if (!sh) throw new Error('書き込み先のシート（gid=' + SHEET_ID + '）が見つかりません');
    if (sh.getMaxColumns() < row.length) sh.insertColumnsAfter(sh.getMaxColumns(), row.length - sh.getMaxColumns());
    if (sh.getRange('AI1').getValue() === '') sh.getRange('AG1:AI1').setValues([['受付日時', '受付方法', '党員番号']]);
    sh.appendRow(row);
    SpreadsheetApp.flush(); // 書き込みを確定させてから返事をする
  } finally {
    lock.releaseLock();
  }
  return { ok: true };
}

function doGet() {
  return json({ ok: true });
}

function json(o) {
  return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON);
}
