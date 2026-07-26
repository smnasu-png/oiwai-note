// @ts-check
/**
 * 取り込みの「合体」。
 *
 * スマホと PC の両方で使っていて、それぞれに別の人を登録した、という状況を
 * 壊さずに混ぜる。判断に迷う場面は必ず**残す側**に倒す。消えたデータは
 * 戻らないが、増えた重複は人間が後から消せる。
 */

/** ISO 文字列の新しさ。未入力は「いちばん古い」として扱う。 */
function freshness(person) {
  const t = person && person.updatedAt ? Date.parse(person.updatedAt) : NaN;
  return Number.isNaN(t) ? -Infinity : t;
}

/**
 * 現在のデータに、取り込んだデータを合体させる。どちらも書き換えない。
 *
 * ルール:
 *   - 同じ id が両方にある     → updatedAt が新しい方
 *   - 片方にしかない id        → そのまま追加
 *   - 同じ名前だが id が違う   → 別人として両方残す（勝手に統合しない）
 *   - settings                → 取り込む側（今の端末）を優先
 *
 * @param {any} current 今この端末にあるデータ
 * @param {any} incoming 貼り付けられたデータ
 * @returns {{doc:any, report:{added:number, updated:number, unchanged:number, sameName:string[]}}}
 */
export function mergeDocs(current, incoming) {
  const byId = new Map();
  for (const person of current.people || []) byId.set(person.id, person);

  const report = { added: 0, updated: 0, unchanged: 0, sameName: [] };

  for (const person of incoming.people || []) {
    const mine = byId.get(person.id);
    if (!mine) {
      byId.set(person.id, person);
      report.added += 1;
      continue;
    }
    if (freshness(person) > freshness(mine)) {
      byId.set(person.id, person);
      report.updated += 1;
    }
  }

  const people = [...byId.values()];
  // 「変更なし」は残り全部。取り込みに出てこなかった人も、出てきたが
  // 古かった人も、利用者から見れば等しく「そのまま」なのでまとめて数える。
  report.unchanged = people.length - report.added - report.updated;

  // 同じ名前で id が違う組を拾って報告する（統合はしない）
  const seen = new Map();
  for (const person of people) {
    const key = (person.name || "").trim();
    if (!key) continue;
    seen.set(key, (seen.get(key) || 0) + 1);
  }
  report.sameName = [...seen.entries()].filter(([, n]) => n > 1).map(([name]) => name);

  return {
    doc: {
      ...current,
      // 設定は今の端末のものを残す。移行で前倒し日数が勝手に変わらないように。
      settings: current.settings,
      people,
    },
    report,
  };
}

/**
 * mergeDocs が入力を書き換えていないことを確かめるためのテスト用の入口。
 * 呼び出し側は「失敗しても現在データは無傷」を前提に組んでいるので、
 * その前提自体を回帰テストで押さえる。
 *
 * @param {any} current
 * @param {any} incoming
 * @returns {{currentUntouched:boolean}}
 */
export function mergeCheck(current, incoming) {
  const before = JSON.stringify(current);
  mergeDocs(current, incoming);
  return { currentUntouched: JSON.stringify(current) === before };
}
