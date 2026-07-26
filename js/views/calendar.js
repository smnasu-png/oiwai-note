// @ts-check
/**
 * カレンダー。今月から12か月ぶんを月単位で見る。
 *
 * 日付を7列のマス目に並べる形にはしていない。1か月に数件しか無いので
 * ほとんどが空マスになり、スマホだと文字も小さくなって読めなくなる。
 * 「その月に誰がいるか」を数えるのが目的なので、日付順のリストにしている。
 */

import { groupByMonth } from "../anniversary.js";
import { ANNIV_TYPES } from "../model.js";
import { esc, when } from "../dom.js";

const WEEKDAYS = ["日", "月", "火", "水", "木", "金", "土"];

/** 曜日。Date は表示のためだけに使い、日付の計算には使わない。 */
function weekday(year, month, day) {
  return WEEKDAYS[new Date(year, month - 1, day).getDay()];
}

/**
 * 右端に出す状態。
 *
 * 日付は左に大きく出しているので、ここでは日付を繰り返さない。
 * 名簿の一覧と同じ言い回しに揃えて、画面をまたいでも読み方が変わらないようにする。
 */
function stateText(item) {
  if (item.celebrated) return "祝った";
  if (item.passed) return "過ぎた";
  const n = item.occ.daysUntil;
  if (n === 0) return "今日";
  if (n === 1) return "明日";
  return `あと${n}日`;
}

function line(item) {
  const type = ANNIV_TYPES[item.anniv.type] || ANNIV_TYPES.custom;
  const label =
    item.anniv.type === "custom" && item.anniv.label ? item.anniv.label : type.label;

  const classes = ["calrow"];
  if (item.passed && !item.celebrated) classes.push("passed");
  if (item.celebrated) classes.push("done");
  if (item.occ.daysUntil === 0) classes.push("istoday");

  return `
<a class="${classes.join(" ")}" href="#/person/${esc(item.person.id)}">
  <span class="calday">
    <b>${esc(item.occ.day)}</b>
    <small>${esc(weekday(item.occ.year, item.occ.month, item.occ.day))}</small>
  </span>
  <span class="calbody">
    <span class="calname">${esc(item.person.name)}</span>
    <span class="calmeta"><i class="i i-${esc(type.icon)}"></i>${esc(label)}${when(
      item.nth != null,
      `・${esc(item.nth)}${type.count === "age" ? "歳" : "周年"}`
    )}</span>
  </span>
  <span class="calstate">${esc(stateText(item))}</span>
</a>`;
}

function monthCard(month, isFirst) {
  const heading = `${month.year}年${month.month}月`;
  const head = `
  <div class="calhead">
    <span>${esc(heading)}${when(isFirst, `<span class="chip solid" style="margin-left:8px">今月</span>`)}</span>
    <span class="calcount">${month.count ? `${month.count}人` : "なし"}</span>
  </div>`;

  // 誰もいない月は1行に畳む。12か月ぶん同じ高さで並べると、
  // 中身のある月を探すのにひたすらスクロールすることになる。
  if (!month.count) {
    return `<div class="card calmonth empty-month">${head}</div>`;
  }

  return `
<div class="card calmonth${isFirst ? " current" : ""}">
  ${head}
  ${month.items.map(line).join("")}
</div>`;
}

/**
 * @param {any} doc
 * @param {{y:number,m:number,d:number}} today
 */
export function renderCalendar(doc, today) {
  if (!doc.people.length) {
    return `
<div class="empty">
  <div>まだ誰も登録されていません。</div>
  <div style="margin-top:14px">
    <a class="btn primary" href="#/person/new">最初のひとりを追加</a>
  </div>
</div>`;
  }

  const months = groupByMonth(doc.people, today, doc.settings);
  const total = months.reduce((n, m) => n + m.count, 0);

  return (
    `<div class="hint">今月からの1年間で${total}件。` +
    `月をまとめて見ると、お祝いの準備をまとめてしやすくなります。</div>` +
    months.map((m, i) => monthCard(m, i === 0)).join("")
  );
}
