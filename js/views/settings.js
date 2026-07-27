// @ts-check
/**
 * 設定。中心はデータの持ち出しと取り込み。
 *
 * ファイル操作は iOS で詰まりやすい（<a download> が無反応になる環境がある）ので、
 * **文字でコピペする方式を主役**にしている。LINE の Keep メモでも自分宛 DM でも
 * メモ帳でも渡せて、端末を選ばない。
 */

import { serializeDoc } from "../storage.js";
import { CREDIT, PLATFORMS, handleUrl } from "../model.js";
import { esc } from "../dom.js";

/**
 * @param {any} doc
 */
export function renderSettings(doc) {
  const count = doc.people.length;

  return `
<div class="sect">アプリとして使う</div>
<div class="card">
  <div class="prose">
    ホーム画面に追加すると、アイコンから全画面で開けます。圏外でも使えます。
  </div>

  <div class="howto">
    <div class="howto-name">iPhone / iPad</div>
    <ol>
      <li><b>Safari</b>で開く（Chromeなど他のブラウザだとできません）</li>
      <li>下の共有ボタン（□に↑）を押す</li>
      <li>下にスクロールして<b>「ホーム画面に追加」</b></li>
      <li>右上の「追加」</li>
    </ol>
  </div>

  <div class="howto">
    <div class="howto-name">Android</div>
    <ol>
      <li><b>Chrome</b>で開く</li>
      <li>右上のメニュー（︙）を押す</li>
      <li><b>「アプリをインストール」</b>または「ホーム画面に追加」</li>
    </ol>
  </div>

  <div class="howto">
    <div class="howto-name">パソコン</div>
    <ol>
      <li>Chrome か Edge で開く</li>
      <li>アドレスバー右端の<b>インストールボタン</b>を押す</li>
    </ol>
  </div>

  <div class="hint warn" style="margin-bottom:0">
    <b>先に追加してから、登録を始めてください。</b><br>
    iPhoneはブラウザで開いたときとホーム画面から開いたときで、データを別々の
    場所にしまいます。先にブラウザで入れると、アイコンから開いたとき空に見えます
    （消えたわけではなく、移し替えが要ります）。
  </div>
</div>

<div class="sect">人に教える</div>
<div class="card">
  <div class="fldwrap" style="margin-top:0">
    <input id="share-url" type="text" readonly value="">
  </div>
  <div class="row" style="margin-top:0">
    <button class="primary" data-act="copy-url">URLをコピー</button>
  </div>
  <div class="meta" id="share-msg" style="margin-top:8px"></div>
</div>

<div class="sect">このアプリについて</div>
<div class="card">
  <div class="prose">
    入れたデータは<b>この端末の中だけ</b>に保存されます。どこにも送信されません。
    お友達やリスナーさんの誕生日は個人情報なので、そもそも預からない作りにしています。
  </div>
  <div class="hint" style="margin-bottom:0">
    そのぶん<b>端末どうしで自動同期はしません</b>。機種変やスマホ⇔PCで移すときは、
    下の「文字で書き出す」で全部コピーして、移した先で「文字で読み込む」に貼ってください。
  </div>
</div>

<div class="sect">データを持ち出す</div>
<div class="card">
  <div class="meta">${count}人ぶん。定期的にコピーしてどこかに残しておくと安心です。</div>
  <div class="row">
    <button class="primary" data-act="export-text">文字で書き出す</button>
    <button class="soft" data-act="copy-text">コピー</button>
  </div>
  <div class="fldwrap">
    <textarea id="io-text" style="min-height:150px" placeholder="ここに書き出した文字が出ます">${esc(
      ""
    )}</textarea>
  </div>
  <div class="meta" id="io-msg"></div>
</div>

<div class="sect">データを取り込む</div>
<div class="card">
  <div class="prose">
    上の欄に、別の端末で書き出した文字を貼り付けてから押してください。
  </div>
  <div class="hint">
    <b>合体する</b>は今の${count}人を残したまま、足りない人を足します。
    スマホとPCの両方で使っているときはこちら。<br>
    <b>置き換える</b>は今の${count}人を消して入れ替えます。機種変のときはこちら。<br>
    どちらも取り込む直前の状態が1回だけ退避されるので、間違えたら戻せます。
  </div>
  <div class="row">
    <button class="primary" data-act="merge-text">合体する</button>
    <button data-act="import-text">置き換える</button>
  </div>
  <div class="row">
    <button class="soft" data-act="undo-import">取り込む前に戻す</button>
  </div>
</div>

<div class="sect">アプリ</div>
<div class="card">
  <div class="prose">
    直したはずの画面が古いままのときは、これを押すと最新に入れ替わります。
    <b>データは消えません。</b>
  </div>
  <div class="row">
    <button class="soft" data-act="refresh-app">アプリを最新にする</button>
    <button class="soft" data-act="show-guide">使い方をもう一度見る</button>
  </div>
</div>

<div class="sect">つくった人</div>
<div class="card credit">
  <div class="credit-body">
    <div class="headline">
      <img class="avatar" src="./icons/credit-avatar.png" alt="">
      <div class="who">
        <div class="title">${esc(CREDIT.name)}</div>
        <div class="meta">${esc(CREDIT.role)}</div>
      </div>
    </div>
    <div class="row">
      ${CREDIT.handles
        .map((h) => ({ spec: PLATFORMS[h.platform], url: handleUrl(h.platform, h.value) }))
        .filter((l) => l.spec && l.url)
        .map(
          (l) =>
            `<a class="btn tiny soft" href="${esc(l.url)}" target="_blank" rel="noopener noreferrer">` +
            `${esc(l.spec.label)}</a>`
        )
        .join("")}
    </div>
  </div>
  <img class="credit-art" src="./icons/credit-art.png" alt="">
</div>

<div class="sect">危険な操作</div>
<div class="card">
  <div class="row" style="margin-top:0">
    <button class="danger" data-act="wipe">ぜんぶ消す</button>
  </div>
</div>
`;
}

/** 書き出しの中身を作る。設定画面のボタンから呼ばれる。 */
export function exportText(doc) {
  return serializeDoc(doc);
}
