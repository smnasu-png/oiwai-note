// @ts-check
/**
 * 保存・読み込み・退避。
 *
 * データはこの端末の中だけに置き、どこにも送信しない。
 * この方針はコメントではなく tests/test_no_network.py で機械的に縛っている。
 *
 * 保存先（backend）は差し替えられる。ブラウザでは localStorage を渡し、
 * テストでは素の object を渡す。localStorage は同期 API なので、
 * 入力のたびではなく明示的な保存タイミングでのみ呼ぶこと。
 */

import { emptyDoc, migrate } from "./model.js";

export const KEY = "oiwai:v1:data";
/** 保存中に落ちたとき用の1世代前。 */
export const BAK = `${KEY}.bak`;
/** 取り込み直前の退避。「読み込み前に戻す」で使う。 */
export const PRE_IMPORT = `${KEY}.pre-import`;

function read(backend, key) {
  if (backend && typeof backend.getItem === "function") return backend.getItem(key);
  return backend && key in backend ? backend[key] : null;
}

function write(backend, key, value) {
  if (backend && typeof backend.setItem === "function") backend.setItem(key, value);
  else backend[key] = value;
}

/**
 * 保存用の文字列。設定画面の「文字で書き出す」がそのまま出す中身でもあるので、
 * 人が見て読めるよう字下げしておく。
 */
export function serializeDoc(doc) {
  return JSON.stringify(doc, null, 2);
}

/**
 * 文字列を検証済みのデータに変換する。問題があれば例外を投げ、何も書かない。
 * 取り込みの入口はここ1か所に絞る。
 *
 * @param {string} text
 * @returns {any}
 */
export function parseDoc(text) {
  let data;
  try {
    data = JSON.parse(text);
  } catch {
    throw new Error(
      "はぴはぴカレンダーのデータとして読めませんでした。文字が途中で切れていないか確かめてください。"
    );
  }
  return migrate(data);
}

/**
 * 起動時の読み込み。**ここは決して例外を投げない。**
 * 読めなくてもアプリは起動できないといけないので、空で立ち上げて理由を返す。
 * 壊れた中身は rescued に入れて返し、黙って捨てない（手で救出できる余地を残す）。
 *
 * @param {any} backend
 * @returns {{doc:any, error:string|null, rescued:string|null}}
 */
export function loadFrom(backend) {
  const raw = read(backend, KEY);
  if (raw == null || raw === "") {
    return { doc: emptyDoc(), error: null, rescued: null };
  }
  try {
    return { doc: parseDoc(raw), error: null, rescued: null };
  } catch (e) {
    return { doc: emptyDoc(), error: String((e && e.message) ?? e), rescued: raw };
  }
}

/**
 * 保存。書き換える前に1世代だけ退避してから上書きする。
 *
 * @param {any} backend
 * @param {any} doc
 * @returns {{backend:any}}
 */
export function saveTo(backend, doc) {
  const prev = read(backend, KEY);
  if (prev != null) write(backend, BAK, prev);
  write(backend, KEY, serializeDoc(doc));
  return { backend };
}

/**
 * 取り込み。**検証を全部通ってから初めて書く。**
 * 途中で失敗しても既存データには一切触れない。
 *
 * @param {any} backend
 * @param {string} text
 * @returns {{ok:boolean, backend:any, error:string|null}}
 */
export function importInto(backend, text) {
  let incoming;
  try {
    incoming = parseDoc(text);
  } catch (e) {
    return { ok: false, backend, error: String((e && e.message) ?? e) };
  }

  const prev = read(backend, KEY);
  if (prev != null) write(backend, PRE_IMPORT, prev);
  write(backend, KEY, serializeDoc(incoming));
  return { ok: true, backend, error: null };
}
