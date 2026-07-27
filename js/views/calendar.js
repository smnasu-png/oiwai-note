// @ts-check
/**
 * カレンダー。今月から12か月ぶんを月単位で見る。
 *
 * 日付を7列のマス目に並べる形にはしていない。1か月に数件しか無いので
 * ほとんどが空マスになり、スマホだと文字も小さくなって読めなくなる。
 * 「その月に誰がいるか」を数えるのが目的なので、日付順のリストにしている。
 *
 * 行は person_row.js を名簿と共有する。以前はここだけ左に大きな日付を
 * 出していて、画面を移ると別のアプリのように見えていた。
 * 日付は行の中に入っているし、月ごとにまとまっているのでこれで読める。
 */

import { groupByMonth } from "../anniversary.js";
import { personRow, emptyState } from "./person_row.js";
import { esc, when } from "../dom.js";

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

  const rows = month.items
    .map((item) =>
      personRow(item.person, item, {
        dim: item.passed || item.celebrated,
        today: item.occ.daysUntil === 0,
      })
    )
    .join("");

  return `
<div class="card calmonth${isFirst ? " current" : ""}">
  ${head}
  ${rows}
</div>`;
}

/**
 * @param {any} doc
 * @param {{y:number,m:number,d:number}} today
 */
export function renderCalendar(doc, today) {
  if (!doc.people.length) return emptyState();

  const months = groupByMonth(doc.people, today, doc.settings);
  const total = months.reduce((n, m) => n + m.count, 0);

  return (
    `<div class="hint">今月からの1年間で${total}件。` +
    `月をまとめて見ると、お祝いの準備をまとめてしやすくなります。</div>` +
    months.map((m, i) => monthCard(m, i === 0)).join("")
  );
}
