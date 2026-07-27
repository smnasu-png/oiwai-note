// @ts-check
/**
 * 名簿とカレンダーで共通の「ひとり分の行」。
 *
 * 以前はそれぞれの画面で別々に組んでいて、右端に出すものが違ったり
 * 行の高さが 3px ずれたりして「画面を移ると文字の大きさが変わる」ように
 * 見えていた。別々に書いている限りまたズレるので、1か所にまとめる。
 *
 * 左端はアバター。カレンダーでも日付を大きく出さず、日付は下の行に置く。
 * 月ごとにまとまっているので、月の中の並び順と日付表記で十分読める。
 */

import { ANNIV_TYPES, KINDS } from "../model.js";
import { initialOf } from "../avatars.js";
import { esc, when } from "../dom.js";

const WEEKDAYS = ["日", "月", "火", "水", "木", "金", "土"];

/**
 * 誰も登録されていないときの画面。
 *
 * ホーム・名簿・カレンダーで別々に書いていたら、同じ文言なのに
 * 太さも大きさも句点の有無も違っていた。利用者が最初に見るのはこの画面
 * なので、ここが3種類あるのはいちばん良くない。1つにまとめる。
 */
export function emptyState() {
  return `
<div class="empty">
  <img src="./icons/empty.png" alt="">
  <img class="ornament" src="./icons/ornament.png" alt="">
  <div class="lead">まだ誰も登録されていません</div>
  <div>お友達やリスナーさんの誕生日を入れておくと、近い順に並びます。</div>
  <div class="row"><a class="btn primary" href="#/person/new">最初のひとりを追加</a></div>
</div>`;
}

/** 曜日。Date は表示のためだけに使い、日付の計算には使わない。 */
function weekday(year, month, day) {
  return WEEKDAYS[new Date(year, month - 1, day).getDay()];
}

/** 右端の状態。両方の画面で同じ言い回しにする。 */
export function stateText(item) {
  if (!item) return "";
  if (item.celebrated) return "祝った";
  if (item.passed) return "過ぎた";
  const n = item.occ.daysUntil;
  if (n === 0) return "今日";
  if (n === 1) return "明日";
  return `あと${n}日`;
}

function subline(person, item) {
  const kind = KINDS[person.kind] || "その他";
  if (!item) {
    return `<span class="rowmeta"><span class="clip">${esc(kind)}・記念日はまだありません</span></span>`;
  }

  const type = ANNIV_TYPES[item.anniv.type] || ANNIV_TYPES.custom;
  const label =
    item.anniv.type === "custom" && item.anniv.label ? item.anniv.label : type.label;
  const date = `${item.occ.month}/${item.occ.day}(${weekday(
    item.occ.year,
    item.occ.month,
    item.occ.day
  )})`;

  return `
<span class="rowmeta">
  <i class="i i-${esc(type.icon)}"></i>
  <span class="clip">${esc(date)} ${esc(label)}・${esc(kind)}</span>
</span>`;
}

/**
 * ひとり分の行。
 *
 * @param {any} person
 * @param {any|null} item buildOccurrences の1件。無ければ記念日なし扱い
 * @param {{dim?:boolean, today?:boolean}} [flags]
 */
export function personRow(person, item, flags = {}) {
  const ng = ((person.care || {}).ngTopics || []).length;
  const classes = ["personrow"];
  if (flags.dim) classes.push("dim");
  if (flags.today) classes.push("istoday");

  return `
<a class="${classes.join(" ")}" href="#/person/${esc(person.id)}">
  <span class="avatar blank" data-avatar="${esc(person.id)}">${esc(initialOf(person.name))}</span>
  <span class="rowbody">
    <span class="rowname">${esc(person.name)}</span>
    ${subline(person, item)}
  </span>
  ${when(ng, `<span class="chip red"><i class="i i-warn"></i>${ng}</span>`)}
  <span class="rowstate">${esc(stateText(item))}</span>
</a>`;
}
