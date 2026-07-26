// @ts-check
/**
 * みんな。登録した全員を一覧する。
 *
 * 数百人を想定するが、仮想スクロールは入れない。検索で絞れるので、
 * 「初期100件 + もっと見る」で足りる。複雑さに見合わない。
 */

import { nextOccurrence } from "../anniversary.js";
import { ANNIV_TYPES, KINDS } from "../model.js";
import { esc, when } from "../dom.js";

const PAGE = 100;

function nextLabel(person, today) {
  const live = (person.anniversaries || []).filter((a) => !a.hidden);
  if (!live.length) return "記念日なし";
  const soonest = live
    .map((a) => ({ a, occ: nextOccurrence(a, today) }))
    .sort((x, y) => x.occ.daysUntil - y.occ.daysUntil)[0];
  const type = ANNIV_TYPES[soonest.a.type] || ANNIV_TYPES.custom;
  return `${type.icon} ${soonest.occ.month}/${soonest.occ.day}`;
}

function row(person, today) {
  const care = person.care || {};
  const ng = (care.ngTopics || []).length;
  return `
<div class="card" style="padding:12px 14px">
  <div class="chips">
    <span class="chip plain">${esc(KINDS[person.kind] || "その他")}</span>
    <span class="chip">${esc(nextLabel(person, today))}</span>
    ${when(ng, `<span class="chip red">⚠ ${ng}件</span>`)}
  </div>
  <div class="title" style="margin:6px 0 2px">${esc(person.name)}</div>
  ${when(
    (person.tags || []).length,
    `<div class="meta">${esc((person.tags || []).join(" / "))}</div>`
  )}
  <div class="row">
    <a class="btn tiny soft" href="#/person/${esc(person.id)}">編集</a>
  </div>
</div>`;
}

/**
 * @param {any} doc
 * @param {{y:number,m:number,d:number}} today
 */
export function renderPeople(doc, today) {
  const people = doc.people.filter((p) => !p.archived);

  if (!people.length) {
    return `
<div class="empty">
  <div>まだ誰も登録されていません。</div>
  <div style="margin-top:14px">
    <a class="btn primary" href="#/person/new">最初のひとりを追加</a>
  </div>
</div>`;
  }

  const sorted = [...people].sort((a, b) =>
    (a.kana || a.name).localeCompare(b.kana || b.name, "ja")
  );
  const shown = sorted.slice(0, PAGE);

  return (
    `<div class="hint">${people.length}人を登録中。` +
    `${when(sorted.length > PAGE, `ここには先頭${PAGE}人だけ出しています。`)}</div>` +
    shown.map((p) => row(p, today)).join("") +
    `<div class="row" style="margin:18px 0 8px">
       <a class="btn primary wide" href="#/person/new">＋ 追加する</a>
     </div>`
  );
}
