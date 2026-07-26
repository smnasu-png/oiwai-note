// @ts-check
/**
 * みんな。登録した全員を一覧する。
 *
 * カードを積むのではなく行で詰める。1人ずつ大きなカードにすると画面に
 * 4人しか入らず、「誰がいたか」を見渡すという一覧の目的を果たせない。
 *
 * 数百人を想定するが仮想スクロールは入れない。「初期100件＋もっと見る」で足りる。
 */

import { buildOccurrences } from "../anniversary.js";
import { ANNIV_TYPES, KINDS } from "../model.js";
import { initialOf } from "../avatars.js";
import { esc, when } from "../dom.js";

const PAGE = 100;

/**
 * その人の次のお祝いを短く出す。
 *
 * 以前は「7/29」とだけ出していて、何の日でいつ来るのか読み取れなかった。
 * 種類のアイコン・日付・区分までを1行に収める。
 */
function subline(person, item) {
  const kind = KINDS[person.kind] || "その他";
  if (!item) {
    return `<span class="calmeta">${esc(kind)}・記念日はまだありません</span>`;
  }
  const type = ANNIV_TYPES[item.anniv.type] || ANNIV_TYPES.custom;
  const label =
    item.anniv.type === "custom" && item.anniv.label ? item.anniv.label : type.label;
  // 記念日名が長いと2行に折り返して行の高さが揃わなくなるので、省略して1行に収める
  return `
<span class="calmeta">
  <i class="i i-${esc(type.icon)}"></i>
  <span class="clip">${esc(item.occ.month)}/${esc(item.occ.day)} ${esc(label)}・${esc(kind)}</span>
</span>`;
}

function untilText(item) {
  if (!item) return "";
  const n = item.occ.daysUntil;
  return n === 0 ? "今日" : n === 1 ? "明日" : `あと${n}日`;
}

function row(person, item) {
  const ng = ((person.care || {}).ngTopics || []).length;
  return `
<a class="personrow" href="#/person/${esc(person.id)}">
  <span class="avatar blank" data-avatar="${esc(person.id)}">${esc(initialOf(person.name))}</span>
  <span class="calbody">
    <span class="calname">${esc(person.name)}</span>
    ${subline(person, item)}
  </span>
  ${when(ng, `<span class="chip red"><i class="i i-warn"></i>${ng}</span>`)}
  <span class="calstate">${esc(untilText(item))}</span>
</a>`;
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
  <div class="lead">まだ誰も登録されていません</div>
  <div class="row"><a class="btn primary" href="#/person/new">最初のひとりを追加</a></div>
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
    `<div class="sect">五十音順 ${people.length}人</div>` +
    `<div class="rowlist">${shown.map((p) => row(p, soonest.get(p.id))).join("")}</div>` +
    when(
      sorted.length > PAGE,
      `<div class="hint">ここには先頭${PAGE}人だけ出しています。</div>`
    ) +
    `<div class="row" style="margin:16px 0 8px">
       <a class="btn primary wide" href="#/person/new">＋ 追加する</a>
     </div>`
  );
}
