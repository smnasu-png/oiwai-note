// @ts-check
/**
 * 描画ヘルパ。
 *
 * 数百件を扱うので、1件ずつ appendChild せず、文字列を全部連結して
 * innerHTML に一度だけ代入する（haishin-navi の task_dashboard.py と同じ流儀）。
 * その代わり、動的な文字列は例外なく esc() を通すこと。
 */

const ESCAPES = {
  "&": "&amp;",
  "<": "&lt;",
  ">": "&gt;",
  '"': "&quot;",
  "'": "&#39;",
};

/**
 * HTML に埋め込める形にする。
 *
 * VTuber 名には <3 や & が普通に入るので、素で埋めると描画が壊れる。
 * 未入力（null / undefined）は空文字にするが、0 や false は
 * まとめて空にしない（未入力とゼロは別物）。
 *
 * @param {unknown} value
 * @returns {string}
 */
export function esc(value) {
  if (value == null) return "";
  return String(value).replace(/[&<>"']/g, (ch) => ESCAPES[ch]);
}

/**
 * 条件が真のときだけ文字列を返す。テンプレート内の三項演算子を減らす。
 * @param {unknown} cond
 * @param {string} html
 * @returns {string}
 */
export function when(cond, html) {
  return cond ? html : "";
}

/**
 * 要素を1つ取る。見つからなければ例外（画面の組み立てミスを早く気づくため）。
 * @param {string} selector
 * @returns {HTMLElement}
 */
export function $(selector) {
  const el = document.querySelector(selector);
  if (!el) throw new Error(`要素が見つかりません: ${selector}`);
  return /** @type {HTMLElement} */ (el);
}
