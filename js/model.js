// @ts-check
/**
 * データのかたちと、その検証・バージョン移行。
 *
 * 保存は人物中心（1人が複数の記念日を持つ）、描画は記念日中心。
 * 橋渡しは anniversary.js の buildOccurrences が担当する。
 */

import { isLeapYear } from "./anniversary.js";

/** 保存フォーマットのバージョン。かたちを変えたら上げて MIGRATIONS に1段足す。 */
export const SCHEMA_VERSION = 1;

/**
 * 記念日の種類。**新しい種類を足すときは、ここに1行足すだけでよい。**
 *
 * count は数の数え方: "age" なら「◯歳」、"anniv" なら「◯周年」。
 * icon は icons/ui/<icon>.png の名前（絵文字ではない。OS ごとに見た目が
 * 変わってしまうため、自前のアイコンに統一している）。
 */
export const ANNIV_TYPES = {
  birthday: { label: "誕生日", icon: "birthday", count: "age" },
  debut: { label: "デビュー日", icon: "debut", count: "anniv" },
  collab: { label: "初コラボ記念日", icon: "collab", count: "anniv" },
  joined: { label: "加入日", icon: "joined", count: "anniv" },
  milestone: { label: "達成日", icon: "milestone", count: "anniv" },
  custom: { label: "記念日", icon: "custom", count: "anniv" },
};

/** 相手の区分。 */
export const KINDS = {
  vtuber: "VTuber",
  listener: "リスナーさん",
  other: "その他",
};

const DAYS_IN_MONTH = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];

/**
 * その月の最終日。年が未入力のときの 2 月は 29 まで許す。
 * 「閏年生まれだが生年は非公開」という相手が実在するため。
 */
function daysInMonth(month, year) {
  if (month === 2) return year == null || isLeapYear(year) ? 29 : 28;
  return DAYS_IN_MONTH[month - 1];
}

/**
 * 記念日の日付として成立するか。問題なければ null、あれば人が読めるメッセージ。
 *
 * @param {{month?:any, day?:any, year?:any}} anniv
 * @returns {string|null}
 */
export function validateAnniversary(anniv) {
  const { month, day, year } = anniv;

  if (!Number.isInteger(month)) return "月を入れてください";
  if (month < 1 || month > 12) return "月は1〜12で入れてください";
  if (!Number.isInteger(day)) return "日を入れてください";
  if (day < 1) return "日は1以上で入れてください";

  const last = daysInMonth(month, year);
  if (day > last) return `${month}月は${last}日までです`;

  return null;
}

/** まっさらな保存データ。 */
export function emptyDoc() {
  return {
    schemaVersion: SCHEMA_VERSION,
    settings: {
      leadDays: 7,
      defaultLeapPolicy: "feb28",
      lastBackupAt: null,
      sortMode: "soon",
    },
    people: [],
  };
}

/** v(N) → v(N+1) の変換。かたちを変えたときにここへ足す。 */
const MIGRATIONS = {};

/**
 * 読み込んだデータを今のバージョンに揃える。
 *
 * 「新しいバージョンで作られたデータを古いアプリで開いて黙って壊す」が
 * いちばん重い事故なので、そこは初回から明示的に拒否する。
 * 検証を全部通ってから初めて呼び出し側が保存する前提。
 *
 * @param {any} doc
 * @returns {any}
 */
export function migrate(doc) {
  if (!doc || typeof doc !== "object" || Array.isArray(doc)) {
    throw new Error("おいわいノートのデータとして読めませんでした。");
  }
  if (!Number.isInteger(doc.schemaVersion)) {
    throw new Error("おいわいノートのデータではないようです（バージョン情報がありません）。");
  }
  if (!Array.isArray(doc.people)) {
    throw new Error("おいわいノートのデータではないようです（登録リストが見つかりません）。");
  }
  if (doc.schemaVersion > SCHEMA_VERSION) {
    throw new Error(
      `このデータは新しいバージョンのおいわいノートで作られています` +
        `（データ v${doc.schemaVersion} / このアプリ v${SCHEMA_VERSION}）。アプリを更新してください。`
    );
  }

  let out = doc;
  while (out.schemaVersion < SCHEMA_VERSION) {
    const step = MIGRATIONS[out.schemaVersion];
    if (!step) {
      throw new Error(`おいわいノート: v${out.schemaVersion} からの移行方法がありません。`);
    }
    out = step(out);
  }
  return out;
}
