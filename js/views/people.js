// @ts-check
/**
 * みんな。登録した全員を一覧する。
 *
 * 数百人を想定するが、仮想スクロールは入れない。検索で絞れるので
 * 「初期100件 + もっと見る」で足りる。複雑さに見合わない。
 */

import { buildOccurrences } from "../anniversary.js";
import { ANNIV_TYPES, KINDS } from "../model.js";
import { initialOf } from "../avatars.js";
import { esc, when } from "../dom.js";

const PAGE = 100;

/**
 * その人の「次にお祝いする日」を1行の文章にする。
 *
 * 以前は「🎏 7/29」とだけ出していたが、それが何の日で、
 * いつ来るのかが読み取れなかった。何の日か・あと何日かまで書く。
 */
function nextLine(item) {
  if (!item) return `<div class="meta">記念日はまだ登録されていません</div>`;

  const type = ANNIV_TYPES[item.anniv.type] || ANNIV_TYPES.custom;
  const label =
    item.anniv.type === "custom" && item.anniv.label ? item.anniv.label : type.label;

  const whenText =
    item.occ.daysUntil === 0
      ? "今日"
      : item.occ.daysUntil === 1
        ? "明日"
        : `あと${item.occ.daysUntil}日`;

  return `
<div class="meta">
  <span class="nextlabel">次のお祝い</span>
  <i class="i i-${esc(type.icon)}"></i>
  <b>${esc(item.occ.month)}月${esc(item.occ.day)}日</b>
  <span>${esc(label)}</span>
  <span class="chip ${item.occ.daysUntil <= 7 ? "" : "plain"}">${esc(whenText)}</span>
</div>`;
}

function row(person, item) {
  const care = person.care || {};
  const ng = (care.ngTopics || []).length;

  return `
<div class="card" style="padding:12px 14px">
  <div class="chips">
    <span class="chip plain">${esc(KINDS[person.kind] || "その他")}</span>
    ${(person.tags || []).map((t) => `<span class="chip plain">${esc(t)}</span>`).join("")}
    ${when(ng, `<span class="chip red"><i class="i i-warn"></i>${ng}件</span>`)}
  </div>
  <div class="headline" style="margin:7px 0 4px">
    <span class="avatar blank" data-avatar="${esc(person.id)}">${esc(initialOf(person.name))}</span>
    <div style="min-width:0;flex:1">
      <div class="title">${esc(person.name)}</div>
      ${nextLine(item)}
    </div>
  </div>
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

  // 近い順に並んでいるので、人ごとに最初に出てきたものが「次のお祝い」になる
  const soonest = new Map();
  for (const item of buildOccurrences(people, today, doc.settings)) {
    if (!soonest.has(item.person.id)) soonest.set(item.person.id, item);
  }

  const sorted = [...people].sort((a, b) =>
    (a.kana || a.name).localeCompare(b.kana || b.name, "ja")
  );
  const shown = sorted.slice(0, PAGE);

  return (
    `<div class="hint">${people.length}人を登録中（五十音順）。` +
    `${when(sorted.length > PAGE, `ここには先頭${PAGE}人だけ出しています。`)}</div>` +
    shown.map((p) => row(p, soonest.get(p.id))).join("") +
    `<div class="row" style="margin:18px 0 8px">
       <a class="btn primary wide" href="#/person/new">＋ 追加する</a>
     </div>`
  );
}
