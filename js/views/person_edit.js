// @ts-check
/**
 * ひとりぶんの編集画面。基本 / 呼び方・気配り / 記念日 の3節。
 *
 * 保存は明示ボタンのみ。localStorage は同期 API なので入力のたびに書かない。
 *
 * 敬称を別欄にするのはやめた。呼び方に「みかんちゃん」と入れれば敬称は
 * 分かるので二重入力になっていた（お祝い文の自動生成に使う想定だったが、
 * その機能はスコープ外にしたので使い道が無くなった）。
 */

import {
  ACTIVE_HOURS,
  ANNIV_TYPES,
  KINDS,
  PLATFORMS,
  validateAnniversary,
} from "../model.js";
import { initialOf } from "../avatars.js";
import { esc, when } from "../dom.js";

/** 新規追加時はまだ id が無いので、保存されるまで画像をここに置いておく。 */
let pendingAvatar = null;

export function setPendingAvatar(dataUrl) {
  pendingAvatar = dataUrl;
}
export function takePendingAvatar() {
  const held = pendingAvatar;
  pendingAvatar = null;
  return held;
}

/** 最初に出しておく行。ここに無い種類も「リンクを足す」で選べる。 */
const DEFAULT_LINKS = ["x", "youtube", "wishlist"];

function linkRow(handle) {
  const platform = (handle && handle.platform) || "other";
  const spec = PLATFORMS[platform] || PLATFORMS.other;
  return `
<div class="link-row cols" style="align-items:flex-end">
  <div class="fldwrap" style="flex:0 0 40%">
    <label class="fld">種類</label>
    <select class="h-platform">${options(PLATFORMS, platform)}</select>
  </div>
  <div class="fldwrap" style="flex:1">
    <label class="fld">アドレス</label>
    <input class="h-value" type="text" inputmode="url" autocapitalize="off"
           spellcheck="false" value="${esc(handle && handle.value)}"
           placeholder="${esc(spec.placeholder)}">
  </div>
  <button class="soft tiny" data-act="remove-link" style="margin-bottom:13px">消す</button>
</div>`;
}

/** 保存済みのリンクを並べる。何も無ければ、よく使う3種を空で出しておく。 */
function linkRows(handles) {
  const saved = handles && handles.length ? handles : null;
  if (saved) return saved.map(linkRow);
  return DEFAULT_LINKS.map((platform) => linkRow({ platform, value: "" }));
}

function options(table, selected) {
  return Object.entries(table)
    .map(
      ([key, val]) =>
        `<option value="${esc(key)}"${key === selected ? " selected" : ""}>` +
        `${esc(typeof val === "string" ? val : val.label)}</option>`
    )
    .join("");
}

function numberOptions(from, to, selected, unit) {
  let html = `<option value=""${selected == null ? " selected" : ""}>--</option>`;
  for (let n = from; n <= to; n += 1) {
    html += `<option value="${n}"${n === selected ? " selected" : ""}>${n}${unit}</option>`;
  }
  return html;
}

/**
 * 年の選択肢。誕生日は昔まで、デビューや達成日はこれからの年も要る。
 * 年は任意なので「未入力」を先頭に置く。
 */
function yearOptions(selected) {
  let html = `<option value=""${selected == null ? " selected" : ""}>未入力</option>`;
  for (let y = thisYear + 2; y >= thisYear - 80; y -= 1) {
    html += `<option value="${y}"${y === selected ? " selected" : ""}>${y}年</option>`;
  }
  return html;
}

/** 年の選択肢を作るのに要る。new Date() は main.js だけが呼ぶので、外から渡す。 */
let thisYear = 2026;

export function setThisYear(year) {
  thisYear = year;
}

function annivRow(a) {
  const v = a || {};
  return `
<div class="anniv-row card" style="margin:10px 0;padding:12px">
  <input type="hidden" class="a-id" value="${esc(v.id || "")}">
  <div class="fldwrap" style="margin-top:0">
    <label class="fld">種類</label>
    <select class="a-type">${options(ANNIV_TYPES, v.type || "birthday")}</select>
  </div>
  <div class="cols">
    <div class="fldwrap">
      <label class="fld">月</label>
      <select class="a-month">${numberOptions(1, 12, v.month, "月")}</select>
    </div>
    <div class="fldwrap">
      <label class="fld">日</label>
      <select class="a-day">${numberOptions(1, 31, v.day, "日")}</select>
    </div>
    <div class="fldwrap">
      <label class="fld">年（任意）</label>
      <select class="a-year">${yearOptions(v.year)}</select>
    </div>
  </div>
  <div class="fldwrap">
    <label class="fld">メモ（去年なにを贈ったか等）</label>
    <input class="a-note" type="text" value="${esc(v.note)}">
  </div>
  <div class="row">
    <button class="tiny soft" data-act="remove-anniv">この記念日を消す</button>
  </div>
</div>`;
}

/** 既に他の人に付けたタグを、選ぶだけで足せるように並べる。 */
function tagPicker(allTags, mine) {
  if (!allTags.length) {
    return `<div class="meta" style="margin-top:6px">
      タグを入れると、次からは選ぶだけで足せるようになります。</div>`;
  }
  const chosen = new Set(mine);
  return `
<div class="chips" style="margin-top:8px">
  ${allTags
    .map(
      (t) =>
        `<button type="button" class="tagchip${chosen.has(t) ? " on" : ""}" ` +
        `data-act="toggle-tag" data-tag="${esc(t)}">${esc(t)}</button>`
    )
    .join("")}
</div>`;
}

function avatarBlock(person) {
  const name = person.name || "";
  return `
<div class="fldwrap" style="margin-top:0">
  <label class="fld">登録アイコン（任意）</label>
  <div class="headline">
    <span class="avatar big blank" id="avatar-slot"
          ${person.id ? `data-avatar="${esc(person.id)}"` : ""}>${esc(initialOf(name))}</span>
    <div>
      <div class="row" style="margin-top:0">
        <button class="tiny soft" data-act="pick-avatar">画像を選ぶ</button>
        <button class="tiny soft" data-act="clear-avatar">消す</button>
      </div>
      <div class="meta" style="margin-top:6px">端末の中に小さくして保存します</div>
    </div>
  </div>
  <input type="file" id="avatar-file" accept="image/*" hidden>
</div>`;
}

/**
 * @param {any|null} person 新規なら null
 * @param {string[]} allTags 既に使われているタグ
 */
export function renderPersonEdit(person, allTags = []) {
  const p = person || {};
  const care = p.care || {};
  const tags = p.tags || [];
  const annivs = p.anniversaries && p.anniversaries.length ? p.anniversaries : [null];

  return `
<input type="hidden" id="p-id" value="${esc(p.id || "")}">

<div class="sect">基本</div>
<div class="card">
  ${avatarBlock(p)}
  <div class="fldwrap">
    <label class="fld">表示名（一覧に出る名前・本名は入れないでください）</label>
    <input id="p-name" type="text" value="${esc(p.name)}" placeholder="みかんちゃん">
  </div>
  <div class="cols">
    <div class="fldwrap">
      <label class="fld">よみ（並び順に使う・任意）</label>
      <input id="p-kana" type="text" value="${esc(p.kana)}" placeholder="みかん">
    </div>
    <div class="fldwrap">
      <label class="fld">区分</label>
      <select id="p-kind">${options(KINDS, p.kind || "vtuber")}</select>
    </div>
  </div>
  <div class="fldwrap">
    <label class="fld">タグ（読点かカンマ区切り。下から選んでも足せます）</label>
    <input id="p-tags" type="text" value="${esc(tags.join("、"))}" placeholder="同期、コラボ済">
    ${tagPicker(allTags, tags)}
  </div>
</div>

<div class="sect">リンク</div>
<div class="card">
  <div class="meta" style="margin-bottom:6px">
    入れておくと、カードから直接ひらけます。@から始まる書き方でもURLでもかまいません。
  </div>
  <div id="links">${linkRows(p.handles).join("")}</div>
  <div class="row">
    <button class="soft tiny" data-act="add-link">＋ リンクを足す</button>
  </div>
</div>

<div class="sect">呼び方・気配り</div>
<div class="card">
  <div class="fldwrap" style="margin-top:0">
    <label class="fld">呼び方（空なら表示名をそのまま使います）</label>
    <input id="c-callname" type="text" value="${esc(care.callName)}"
           placeholder="表示名と同じなら空でOK">
  </div>
  <div class="fldwrap">
    <label class="fld">呼び方の注意</label>
    <input id="c-callnote" type="text" value="${esc(care.callNote)}"
           placeholder="配信中はフルネームNG、略称で">
  </div>
  <div class="fldwrap">
    <label class="fld">触れない話題（読点区切り・カードの表に出ます）</label>
    <input id="c-ng" type="text" value="${esc((care.ngTopics || []).join("、"))}"
           placeholder="前世、年齢">
  </div>
  <div class="fldwrap">
    <label class="fld">好きな話題（読点区切り・任意）</label>
    <input id="c-ok" type="text" value="${esc((care.okTopics || []).join("、"))}"
           placeholder="猫、ホラゲ">
  </div>
  <div class="fldwrap">
    <label class="fld">好きな物（贈り物を選ぶときに）</label>
    <input id="c-likes" type="text" value="${esc((care.likes || []).join("、"))}"
           placeholder="紅茶、シルバニア、辛いもの">
  </div>
  <div class="cols">
    <div class="fldwrap">
      <label class="fld">活動時間帯</label>
      <select id="c-hours">
        <option value=""${care.activeHours ? "" : " selected"}>選んでください</option>
        ${options(ACTIVE_HOURS, care.activeHours)}
        ${when(
          care.activeHours && !(care.activeHours in ACTIVE_HOURS),
          // 選択式にする前の自由入力を消さずに残す
          `<option value="${esc(care.activeHours)}" selected>${esc(care.activeHours)}</option>`
        )}
      </select>
    </div>
    <div class="fldwrap">
      <label class="fld">連絡の作法</label>
      <input id="c-contact" type="text" value="${esc(care.contactStyle)}" placeholder="DMは可">
    </div>
  </div>
  <div class="fldwrap">
    <label class="fld">そのほかのメモ</label>
    <textarea id="c-note">${esc(care.note)}</textarea>
  </div>
</div>

<div class="sect">記念日</div>
<div id="annivs">${annivs.map(annivRow).join("")}</div>
<div class="row">
  <button class="soft" data-act="add-anniv">＋ 記念日を足す</button>
</div>

<div class="err" id="formerr"></div>

<div class="row" style="margin-top:18px">
  <button class="primary wide" data-act="save-person">保存する</button>
</div>
<div class="row">
  <a class="btn soft" href="#/home">やめる</a>
  ${when(p.id, `<button class="danger" data-act="delete-person" data-id="${esc(p.id)}">この人を消す</button>`)}
</div>

<script type="text/template" id="anniv-template">${annivRow(null)}</script>
<script type="text/template" id="link-template">${linkRow({ platform: "other", value: "" })}</script>
`;
}

/* --- フォームの読み取り --- */

function val(id) {
  const el = /** @type {HTMLInputElement|null} */ (document.getElementById(id));
  return el ? el.value.trim() : "";
}

/** 読点・カンマ どちらでも区切れるようにする。 */
export function splitList(text) {
  return text
    .split(/[、,]/)
    .map((s) => s.trim())
    .filter(Boolean);
}

function numOrNull(text) {
  if (text === "") return null;
  const n = Number(text);
  return Number.isFinite(n) ? Math.trunc(n) : NaN;
}

function pick(row, cls) {
  const el = /** @type {HTMLInputElement|null} */ (row.querySelector(cls));
  return el ? el.value.trim() : "";
}

/**
 * 画面のフォームを読んで person を組み立てる。
 * 問題があれば error にメッセージを入れて返し、呼び出し側は保存しない。
 *
 * @returns {{person:any, error:string|null}}
 */
export function collectPersonForm() {
  const name = val("p-name");
  if (!name) return { person: null, error: "表示名を入れてください" };

  const anniversaries = [];
  const rows = Array.from(document.querySelectorAll(".anniv-row"));

  for (const row of rows) {
    const month = numOrNull(pick(row, ".a-month"));
    const day = numOrNull(pick(row, ".a-day"));
    const year = numOrNull(pick(row, ".a-year"));

    // 3つとも空の行は「まだ入れていない」とみなして黙って捨てる
    if (month === null && day === null && year === null) continue;

    const anniv = {
      id: pick(row, ".a-id") || null,
      type: pick(row, ".a-type") || "birthday",
      month,
      day,
      year,
      leapPolicy: "feb28",
      countStyle: "auto",
      leadDaysOverride: null,
      lastCelebratedYear: null,
      note: pick(row, ".a-note"),
      hidden: false,
    };

    const problem = validateAnniversary(anniv);
    if (problem) {
      const label = (ANNIV_TYPES[anniv.type] || ANNIV_TYPES.custom).label;
      return { person: null, error: `${label}: ${problem}` };
    }
    anniversaries.push(anniv);
  }

  return {
    error: null,
    person: {
      id: val("p-id") || null,
      name,
      kana: val("p-kana"),
      kind: val("p-kind") || "vtuber",
      tags: splitList(val("p-tags")),
      // 入力された生の文字列を持ち、URL への変換は表示のたびに行う
      // （危ない書き方が保存されていても、リンクとしては出ない）
      handles: Array.from(document.querySelectorAll(".link-row"))
        .map((row) => ({
          platform: pick(row, ".h-platform") || "other",
          value: pick(row, ".h-value"),
        }))
        .filter((h) => h.value),
      care: {
        // 空なら表示名をそのまま呼び方として使う
        callName: val("c-callname") || name,
        callNote: val("c-callnote"),
        ngTopics: splitList(val("c-ng")),
        okTopics: splitList(val("c-ok")),
        likes: splitList(val("c-likes")),
        activeHours: val("c-hours"),
        contactStyle: val("c-contact"),
        note: val("c-note"),
      },
      anniversaries,
      archived: false,
    },
  };
}
