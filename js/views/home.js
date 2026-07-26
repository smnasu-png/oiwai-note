// @ts-check
/**
 * ホーム画面。次に来る記念日を近い順に並べる。
 *
 * このアプリの肝は「呼び方」と「地雷（NG話題）」をカードの表面に常時出すこと。
 * 詳細を開かないと見えない場所に置いたら、その機能は無いのと同じになる。
 */

import { buildOccurrences, daysSinceBackup } from "../anniversary.js";
import { ANNIV_TYPES } from "../model.js";
import { initialOf } from "../avatars.js";
import { esc, when } from "../dom.js";

/** 何日ぶん放置したら書き出しを促すか。 */
const BACKUP_NAG_DAYS = 30;

const SECTIONS = [
  ["today", "今日"],
  ["soon", "もうすぐ"],
  ["month", "今月あたり"],
  ["later", "このあと"],
];

/** 「◯歳」か「◯周年」か。記念日ごとの countStyle が指定されていればそちらを優先。 */
function countChip(item) {
  if (item.nth == null) return "";
  const type = ANNIV_TYPES[item.anniv.type] || ANNIV_TYPES.custom;
  const style = item.anniv.countStyle && item.anniv.countStyle !== "auto"
    ? item.anniv.countStyle
    : type.count;
  if (style === "none") return "";
  const text = style === "age" ? `${item.nth}歳` : `${item.nth}周年`;
  return `<span class="chip warm">${esc(text)}</span>`;
}

function careLine(care) {
  if (!care) return "";
  const bits = [];
  if (care.callName) bits.push(`呼び方 ${care.callName}`);
  if (care.activeHours) bits.push(`活動 ${care.activeHours}`);
  if (!bits.length) return "";
  return `<div class="meta">${esc(bits.join(" · "))}</div>`;
}

function ngChips(care) {
  const ng = (care && care.ngTopics) || [];
  if (!ng.length) return "";
  return (
    `<div class="chips" style="margin-top:7px">` +
    ng.map((t) => `<span class="chip red"><i class="i i-warn"></i>${esc(t)}</span>`).join("") +
    `</div>`
  );
}

function card(item) {
  const type = ANNIV_TYPES[item.anniv.type] || ANNIV_TYPES.custom;
  const label = item.anniv.type === "custom" && item.anniv.label
    ? item.anniv.label
    : type.label;
  const classes = ["card"];
  if (item.bucket === "today") classes.push("today");
  if (item.celebrated) classes.push("done");

  return `
<div class="${classes.join(" ")}">
  <div class="chips">
    <span class="chip"><i class="i i-${esc(type.icon)}"></i>${esc(label)}</span>
    <span class="chip ${item.bucket === "today" ? "solid" : ""}">${esc(item.label)}</span>
    ${countChip(item)}
    ${when(item.celebrated, `<span class="chip plain">祝った</span>`)}
  </div>
  <div class="headline" style="margin:8px 0 4px">
    <span class="avatar blank" data-avatar="${esc(item.person.id)}">${esc(
      initialOf(item.person.name)
    )}</span>
    <div style="min-width:0">
      <div class="title">${esc(item.person.name)}</div>
      ${careLine(item.person.care)}
    </div>
  </div>
  ${ngChips(item.person.care)}
  ${when(item.anniv.note, `<div class="body">${esc(item.anniv.note)}</div>`)}
  <div class="row">
    <button class="tiny ${item.celebrated ? "soft" : ""}" data-act="celebrate"
            data-person="${esc(item.person.id)}" data-anniv="${esc(item.anniv.id)}"
            data-year="${esc(item.occ.year)}">
      ${item.celebrated ? "祝った を取り消す" : "祝った"}
    </button>
    <a class="btn tiny soft" href="#/person/${esc(item.person.id)}">編集</a>
  </div>
</div>`;
}

/**
 * 書き出しを促す帯。
 *
 * localStorage はブラウザのデータ消去で確実に消えるし、技術的に防ぐ手段はない。
 * 防げない以上、忘れた頃に思い出させるのがいちばん効く。
 */
function backupBanner(doc, today) {
  const days = daysSinceBackup(doc.settings.lastBackupAt, today);
  if (days !== null && days < BACKUP_NAG_DAYS) return "";

  const lead =
    days === null
      ? "まだ一度も書き出していません。"
      : `最後に書き出してから${days}日たちました。`;

  return `
<div class="hint warn">
  <b>${esc(lead)}</b><br>
  ブラウザのデータを消すとこのアプリの中身も消えます。
  <a class="btn tiny" href="#/settings" style="margin-top:8px">書き出しにいく</a>
</div>`;
}

function emptyState() {
  return `
<div class="empty">
  <img src="./icons/empty.png" alt="">
  <div>まだ誰も登録されていません。</div>
  <div style="margin-top:14px">
    <a class="btn primary" href="#/person/new">最初のひとりを追加</a>
  </div>
</div>`;
}

/**
 * @param {any} doc
 * @param {{y:number,m:number,d:number}} today
 * @param {string|null} loadError
 * @param {string|null} rescued
 */
export function renderHome(doc, today, loadError, rescued) {
  const warn = loadError
    ? `<div class="hint warn"><b>保存されていたデータを読めませんでした。</b><br>${esc(loadError)}` +
      when(rescued, `<br>元の中身は消さずに残してあります。設定画面から取り出せます。`) +
      `</div>`
    : "";

  if (!doc.people.length) return warn + emptyState();

  const items = buildOccurrences(doc.people, today, doc.settings);
  const banner = backupBanner(doc, today);
  const body = SECTIONS.map(([key, heading]) => {
    const inSection = items.filter((x) => x.bucket === key);
    if (!inSection.length) return "";
    return `<div class="sect">${heading}</div>` + inSection.map(card).join("");
  }).join("");

  return (
    warn +
    banner +
    body +
    `<div class="row" style="margin:18px 0 8px">
       <a class="btn primary wide" href="#/person/new">＋ 追加する</a>
     </div>`
  );
}
