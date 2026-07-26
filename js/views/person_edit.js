// @ts-check
/**
 * ひとりぶんの編集画面。基本 / 呼び方・気配り / 記念日 の3節。
 *
 * 保存は明示ボタンのみ。localStorage は同期 API なので、
 * 入力のたびに書かない。
 */

import { ANNIV_TYPES, KINDS, validateAnniversary } from "../model.js";
import { esc } from "../dom.js";

const HONORIFICS = {
  san: "さん",
  chan: "ちゃん",
  kun: "くん",
  none: "呼び捨て",
  custom: "その他",
};

function options(table, selected) {
  return Object.entries(table)
    .map(
      ([key, val]) =>
        `<option value="${esc(key)}"${key === selected ? " selected" : ""}>` +
        `${esc(typeof val === "string" ? val : val.label)}</option>`
    )
    .join("");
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
      <input class="a-month" type="number" inputmode="numeric" min="1" max="12"
             placeholder="6" value="${esc(v.month)}">
    </div>
    <div class="fldwrap">
      <label class="fld">日</label>
      <input class="a-day" type="number" inputmode="numeric" min="1" max="31"
             placeholder="5" value="${esc(v.day)}">
    </div>
    <div class="fldwrap">
      <label class="fld">年（任意）</label>
      <input class="a-year" type="number" inputmode="numeric"
             placeholder="未入力でOK" value="${esc(v.year)}">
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

/**
 * @param {any|null} person 新規なら null
 */
export function renderPersonEdit(person) {
  const p = person || {};
  const care = p.care || {};
  const annivs = p.anniversaries && p.anniversaries.length ? p.anniversaries : [null];

  return `
<input type="hidden" id="p-id" value="${esc(p.id || "")}">

<div class="sect">基本</div>
<div class="card">
  <div class="fldwrap" style="margin-top:0">
    <label class="fld">表示名（本名は入れないでください）</label>
    <input id="p-name" type="text" value="${esc(p.name)}" placeholder="みかんちゃん">
  </div>
  <div class="cols">
    <div class="fldwrap">
      <label class="fld">よみ（検索用・任意）</label>
      <input id="p-kana" type="text" value="${esc(p.kana)}" placeholder="みかん">
    </div>
    <div class="fldwrap">
      <label class="fld">区分</label>
      <select id="p-kind">${options(KINDS, p.kind || "vtuber")}</select>
    </div>
  </div>
  <div class="fldwrap">
    <label class="fld">タグ（読点か カンマ で区切る・任意）</label>
    <input id="p-tags" type="text" value="${esc((p.tags || []).join("、"))}" placeholder="同期、コラボ済">
  </div>
</div>

<div class="sect">呼び方・気配り</div>
<div class="card">
  <div class="cols" style="margin-top:0">
    <div class="fldwrap">
      <label class="fld">敬称</label>
      <select id="c-honorific">${options(HONORIFICS, care.honorific || "san")}</select>
    </div>
    <div class="fldwrap">
      <label class="fld">実際の呼び名</label>
      <input id="c-callname" type="text" value="${esc(care.callName)}" placeholder="みかんちゃん">
    </div>
  </div>
  <div class="fldwrap">
    <label class="fld">呼び方の注意</label>
    <input id="c-callnote" type="text" value="${esc(care.callNote)}"
           placeholder="配信中はフルネームNG、略称で">
  </div>
  <div class="fldwrap">
    <label class="fld">⚠ 触れない話題（読点区切り・カードの表に出ます）</label>
    <input id="c-ng" type="text" value="${esc((care.ngTopics || []).join("、"))}"
           placeholder="前世、年齢">
  </div>
  <div class="fldwrap">
    <label class="fld">好きな話題（読点区切り・任意）</label>
    <input id="c-ok" type="text" value="${esc((care.okTopics || []).join("、"))}"
           placeholder="猫、ホラゲ">
  </div>
  <div class="cols">
    <div class="fldwrap">
      <label class="fld">活動時間帯</label>
      <input id="c-hours" type="text" value="${esc(care.activeHours)}" placeholder="22時〜26時">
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
  ${p.id ? `<button class="danger" data-act="delete-person" data-id="${esc(p.id)}">この人を消す</button>` : ""}
</div>

<script type="text/template" id="anniv-template">${annivRow(null)}</script>
`;
}

/* --- フォームの読み取り --- */

function val(id) {
  const el = /** @type {HTMLInputElement|null} */ (document.getElementById(id));
  return el ? el.value.trim() : "";
}

/** 読点・カンマ どちらでも区切れるようにする。 */
function splitList(text) {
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
      care: {
        honorific: val("c-honorific") || "san",
        callName: val("c-callname"),
        callNote: val("c-callnote"),
        ngTopics: splitList(val("c-ng")),
        okTopics: splitList(val("c-ok")),
        activeHours: val("c-hours"),
        contactStyle: val("c-contact"),
        note: val("c-note"),
      },
      anniversaries,
      archived: false,
    },
  };
}
