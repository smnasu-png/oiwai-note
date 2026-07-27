// @ts-check
/**
 * 名簿。登録した全員を一覧する。
 *
 * カードを積むのではなく行で詰める。1人ずつ大きなカードにすると画面に
 * 4人しか入らず、「誰がいたか」を見渡すという一覧の目的を果たせない。
 *
 * 行そのものは person_row.js に置いてカレンダーと共有する。
 * 数百人を想定するが仮想スクロールは入れない。「初期100件＋もっと見る」で足りる。
 */

import { buildOccurrences } from "../anniversary.js";
import { personRow, emptyState } from "./person_row.js";
import { when } from "../dom.js";

const PAGE = 100;

/**
 * @param {any} doc
 * @param {{y:number,m:number,d:number}} today
 */
export function renderPeople(doc, today) {
  const people = doc.people.filter((p) => !p.archived);

  if (!people.length) return emptyState();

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
    `<div class="rowlist">${shown
      .map((p) => {
        const item = soonest.get(p.id);
        return personRow(p, item, { today: item && item.occ.daysUntil === 0 });
      })
      .join("")}</div>` +
    when(
      sorted.length > PAGE,
      `<div class="hint">ここには先頭${PAGE}人だけ出しています。</div>`
    ) +
    `<div class="row" style="margin:16px 0 8px">
       <a class="btn primary wide" href="#/person/new">＋ 追加する</a>
     </div>`
  );
}
