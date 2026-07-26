// @ts-check
/**
 * 記念日の日付ロジック（純関数のみ）。
 *
 * 設計原則（haishin-navi の deadline_engine.py から継承）:
 *   時刻は呼び出し側から today を注入する。この中で new Date() を直呼びしない。
 *
 * today / 記念日の日付は Date ではなく {y, m, d} の整数三つ組で扱う。
 * 文字列の Date パースを一切しないのが、年跨ぎと TZ ずれの事故を根絶する鍵。
 * （new Date("2026-03-01") は UTC 深夜として解釈され、TZ 次第で前日になる）
 */

/**
 * うるう年か。
 * @param {number} y 西暦
 * @returns {boolean}
 */
export function isLeapYear(y) {
  return (y % 4 === 0 && y % 100 !== 0) || y % 400 === 0;
}

/**
 * a から b までの整数日差。b が過去なら負。
 *
 * Date.UTC を使うのは「UTC で解釈したいから」ではなく、DST や端末 TZ の
 * 変更に影響されない厳密な整数日差が欲しいから。日本に DST は無いが、
 * 海外渡航や端末の TZ 変更でも壊れないようにしている。
 *
 * @param {{y:number,m:number,d:number}} a
 * @param {{y:number,m:number,d:number}} b
 * @returns {number}
 */
export function dayDiff(a, b) {
  return Math.round(
    (Date.UTC(b.y, b.m - 1, b.d) - Date.UTC(a.y, a.m - 1, a.d)) / 86400000
  );
}

/**
 * その年に実際に祝う日を返す。分岐するのは非閏年の 2/29 だけ。
 * 閏年なら leapPolicy は無視して 2/29 のまま。
 *
 * @param {number} year 祝う年
 * @param {number} month 記念日の月 (1-12)
 * @param {number} day 記念日の日 (1-31)
 * @param {"feb28"|"mar01"} leapPolicy 非閏年に 2/28 と 3/1 のどちらで祝うか
 * @returns {{m:number, d:number}}
 */
export function observedDate(year, month, day, leapPolicy) {
  if (month === 2 && day === 29 && !isLeapYear(year)) {
    return leapPolicy === "mar01" ? { m: 3, d: 1 } : { m: 2, d: 28 };
  }
  return { m: month, d: day };
}

/**
 * 次に来る記念日。今年の該当日が未来（当日を含む）なら今年、過ぎていれば来年。
 * 年跨ぎはこの 2 周ループだけで完全に解決する。
 *
 * @param {{month:number, day:number, leapPolicy?:"feb28"|"mar01"}} anniv
 * @param {{y:number,m:number,d:number}} today
 * @returns {{year:number, month:number, day:number, daysUntil:number}}
 */
export function nextOccurrence(anniv, today) {
  const policy = anniv.leapPolicy === "mar01" ? "mar01" : "feb28";
  for (const y of [today.y, today.y + 1]) {
    const o = observedDate(y, anniv.month, anniv.day, policy);
    const daysUntil = dayDiff(today, { y, m: o.m, d: o.d });
    if (daysUntil >= 0) return { year: y, month: o.m, day: o.d, daysUntil };
  }
  // 2 周目で必ず未来になるため到達しない
  throw new Error("nextOccurrence: unreachable");
}

/**
 * ◯周年 / ◯歳 の数。year が未入力なら null（＝画面に数を出さない）。
 *
 * VTuber は年齢・生年非公開が多いため、year は任意入力。ここが null でも
 * 「あと何日」の計算には一切影響しない設計にしてある。
 * 未来の年（デビュー予定を先に登録した等）もエラーにせず null を返す。
 *
 * @param {{year?: number|null}} anniv
 * @param {number} occurrenceYear 次に祝う年
 * @returns {number|null}
 */
export function nthCount(anniv, occurrenceYear) {
  if (anniv.year == null) return null;
  const n = occurrenceYear - anniv.year;
  return n > 0 ? n : null;
}

/**
 * 表示グループへの分類。deadline_engine.bucket() の翻案。
 * 記念日は毎年巡ってくるので overdue（期限切れ）は存在しない。
 *
 * @param {number} daysUntil
 * @param {number} leadDays 何日前から「もうすぐ」に入れるか
 * @returns {"today"|"soon"|"month"|"later"}
 */
export function bucket(daysUntil, leadDays) {
  if (daysUntil === 0) return "today";
  if (daysUntil <= leadDays) return "soon";
  if (daysUntil <= 30) return "month";
  return "later";
}

/**
 * チップに出す短いラベル。deadline_engine.relative_label() と同じ形。
 * leadDays の内側は「あと何日」、外側は日付そのものを出す。
 *
 * @param {{month:number, day:number, daysUntil:number}} occ
 * @param {number} leadDays
 * @returns {string}
 */
export function relativeLabel(occ, leadDays) {
  const n = occ.daysUntil;
  if (n === 0) return "今日";
  if (n === 1) return "明日";
  if (n === 2) return "あさって";
  if (n <= leadDays) return `あと${n}日`;
  return `${occ.month}/${occ.day}`;
}

/**
 * 最後に書き出してから何日たったか。書き出していなければ null。
 *
 * localStorage はブラウザのデータ消去で確実に消えるし、iOS では
 * 長く開かない Safari のデータが自動で消されることもある。技術的に防げないので、
 * 「そろそろ書き出して」と促すためにここで日数を出す。
 *
 * 引数の文字列を解釈するだけで、現在時刻は読まない（today は呼び出し側から）。
 *
 * @param {string|null|undefined} lastBackupAt ISO8601
 * @param {{y:number,m:number,d:number}} today
 * @returns {number|null}
 */
export function daysSinceBackup(lastBackupAt, today) {
  if (!lastBackupAt) return null;
  const at = new Date(lastBackupAt);
  if (Number.isNaN(at.getTime())) return null;
  return dayDiff(
    { y: at.getFullYear(), m: at.getMonth() + 1, d: at.getDate() },
    today
  );
}

/**
 * people[] を「次に来る順の記念日リスト」に平坦化する。ホーム画面の入力になる。
 *
 * 保存は人物中心、描画は記念日中心。その橋渡しをここで一度だけ行い、
 * 画面側は出来上がった配列を並べるだけにする。
 *
 * @param {Array<Object>} people
 * @param {{y:number,m:number,d:number}} today
 * @param {{leadDays?:number}} settings
 * @returns {Array<Object>}
 */
function leadFor(anniv, settings) {
  if (anniv.leadDaysOverride != null) return anniv.leadDaysOverride;
  return settings && settings.leadDays != null ? settings.leadDays : 7;
}

/** 画面が使う1件ぶんの形。buildOccurrences と groupByMonth で共有する。 */
function makeItem(person, anniv, occ, settings) {
  const lead = leadFor(anniv, settings);
  return {
    person,
    anniv,
    occ,
    nth: nthCount(anniv, occ.year),
    bucket: bucket(occ.daysUntil, lead),
    label: relativeLabel(occ, lead),
    // 「今年ぶんはもう祝った」だけ沈める。翌年になれば occ.year が繰り上がって
    // 自動で復活するので、年明けのリセット処理は要らない。
    celebrated: anniv.lastCelebratedYear === occ.year,
    passed: occ.daysUntil < 0,
  };
}

/** archived / hidden を除いた (person, anniv) の組を順に返す。 */
function* livePairs(people) {
  for (const person of people) {
    if (person.archived) continue;
    for (const anniv of person.anniversaries || []) {
      if (anniv.hidden) continue;
      yield [person, anniv];
    }
  }
}

export function buildOccurrences(people, today, settings) {
  const out = [];
  for (const [person, anniv] of livePairs(people)) {
    out.push(makeItem(person, anniv, nextOccurrence(anniv, today), settings));
  }
  out.sort((x, y) => x.occ.daysUntil - y.occ.daysUntil);
  return out;
}

/**
 * 今月から12か月ぶんに振り分ける。カレンダー画面の入力。
 *
 * 空の月も残すのは、年間を通して見たときに月が飛ぶと読みづらいため。
 * 「今月は3人いるからまとめて描く」のような段取りに使う想定。
 *
 * @param {Array<Object>} people
 * @param {{y:number,m:number,d:number}} today
 * @param {{leadDays?:number}} settings
 * @param {number} [months] 何か月ぶん返すか
 * @returns {Array<{year:number, month:number, count:number, items:Array<Object>}>}
 */
export function groupByMonth(people, today, settings, months = 12) {
  const buckets = [];
  const index = new Map();

  for (let step = 0; step < months; step += 1) {
    // 月は 0 始まりに直してから足すと、年またぎが自動で解決する
    const zero = today.m - 1 + step;
    const year = today.y + Math.floor(zero / 12);
    const month = (zero % 12) + 1;
    const bucket = { year, month, count: 0, items: [] };
    index.set(`${year}-${month}`, bucket);
    buckets.push(bucket);
  }

  const placed = new Set();
  for (const item of buildOccurrences(people, today, settings)) {
    const slot = index.get(`${item.occ.year}-${item.occ.month}`);
    if (!slot) continue;
    slot.items.push(item);
    placed.add(item.anniv);
  }

  // 今月ぶんで、すでに過ぎた日も拾う。
  // 「次に来る日」だけで組むと、今日が7/26のとき7/1の人は来年扱いになって
  // 12か月の窓から落ち、「先週この人の誕生日だった」に気づけなくなる。
  for (const [person, anniv] of livePairs(people)) {
    if (placed.has(anniv)) continue;
    const observed = observedDate(today.y, anniv.month, anniv.day, anniv.leapPolicy);
    if (observed.m !== today.m) continue;

    const occ = {
      year: today.y,
      month: observed.m,
      day: observed.d,
      daysUntil: dayDiff(today, { y: today.y, m: observed.m, d: observed.d }),
    };
    if (occ.daysUntil >= 0) continue; // 未来ぶんは上のループで入っている
    buckets[0].items.push(makeItem(person, anniv, occ, settings));
  }

  for (const bucket of buckets) {
    bucket.items.sort((x, y) => x.occ.day - y.occ.day);
    bucket.count = bucket.items.length;
  }

  return buckets;
}
