// @ts-check
/**
 * 登録アイコン（相手の画像）。
 *
 * 画像は IndexedDB に **本体データとは別に** 置く。localStorage 側に base64 で
 * 混ぜると、「文字で書き出す」が 300人で百万文字を超えてLINEに貼れなくなるため。
 * そのかわり、機種変で画像だけは自動では移らない（本体の文字だけが移る）。
 *
 * 保存前に必ず縮小する。元のスマホ写真をそのまま入れると数MBになり、
 * 端末の保存容量をすぐ使い切ってしまう。
 */

/** 保存する最大の一辺（px）。1人あたり数KBに収める。 */
export const AVATAR_BOX = 128;

const DB_NAME = "oiwai-avatars";
const STORE = "avatars";

/**
 * box に収まる大きさを、縦横比を保ったまま求める。元より大きくはしない。
 *
 * @param {number} w
 * @param {number} h
 * @param {number} box
 * @returns {{w:number, h:number}}
 */
export function fitBox(w, h, box) {
  const width = Math.max(Number(w) || 0, 1);
  const height = Math.max(Number(h) || 0, 1);
  const scale = Math.min(box / Math.max(width, height), 1);
  return {
    w: Math.max(Math.round(width * scale), 1),
    h: Math.max(Math.round(height * scale), 1),
  };
}

/**
 * 画像が無い人の丸に入れる頭文字。
 * 絵文字が半分に割れないよう、コードポイント単位で取る。
 *
 * @param {string|null|undefined} name
 * @returns {string}
 */
export function initialOf(name) {
  const trimmed = String(name ?? "").trim();
  if (!trimmed) return "？";
  return [...trimmed][0];
}

/* --- 以下はブラウザでのみ動く（IndexedDB / canvas） --- */

function openDb() {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(DB_NAME, 1);
    req.onupgradeneeded = () => {
      if (!req.result.objectStoreNames.contains(STORE)) req.result.createObjectStore(STORE);
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

function tx(db, mode, run) {
  return new Promise((resolve, reject) => {
    const store = db.transaction(STORE, mode).objectStore(STORE);
    const req = run(store);
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

/** @param {string} personId @param {string} dataUrl */
export async function putAvatar(personId, dataUrl) {
  const db = await openDb();
  return tx(db, "readwrite", (store) => store.put(dataUrl, personId));
}

/** @param {string} personId @returns {Promise<string|null>} */
export async function getAvatar(personId) {
  const db = await openDb();
  const hit = await tx(db, "readonly", (store) => store.get(personId));
  return hit ?? null;
}

/** @param {string} personId */
export async function deleteAvatar(personId) {
  const db = await openDb();
  return tx(db, "readwrite", (store) => store.delete(personId));
}

/**
 * 選ばれたファイルを縮小して data URL にする。
 * 透過は捨てて JPEG にする（丸く切り抜いて表示するので背景は見えない）。
 *
 * @param {File} file
 * @returns {Promise<string>}
 */
export function shrinkToDataUrl(file) {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(file);
    const img = new Image();
    img.onload = () => {
      URL.revokeObjectURL(url);
      const { w, h } = fitBox(img.naturalWidth, img.naturalHeight, AVATAR_BOX);
      const canvas = document.createElement("canvas");
      canvas.width = w;
      canvas.height = h;
      const ctx = canvas.getContext("2d");
      if (!ctx) return reject(new Error("画像を読み込めませんでした"));
      ctx.drawImage(img, 0, 0, w, h);
      resolve(canvas.toDataURL("image/jpeg", 0.78));
    };
    img.onerror = () => {
      URL.revokeObjectURL(url);
      reject(new Error("画像として読めませんでした"));
    };
    img.src = url;
  });
}

/**
 * 描画後に呼ぶ。data-avatar が付いた要素へ、保存済みの画像を流し込む。
 *
 * 画面の組み立ては同期のまま（文字列を innerHTML に一括代入する方式）にして、
 * 非同期な取得だけをあとから被せる。
 *
 * @param {ParentNode} root
 */
export async function hydrateAvatars(root) {
  const slots = [...root.querySelectorAll("[data-avatar]")];
  if (!slots.length) return;

  let db;
  try {
    db = await openDb();
  } catch {
    return; // プライベートブラウズ等で使えないことがある。頭文字のままでよい
  }

  for (const slot of slots) {
    const id = /** @type {HTMLElement} */ (slot).dataset.avatar;
    if (!id) continue;
    let dataUrl = null;
    try {
      dataUrl = await tx(db, "readonly", (store) => store.get(id));
    } catch {
      continue;
    }
    if (!dataUrl) continue;

    const img = document.createElement("img");
    img.className = slot.className.replace("blank", "").trim();
    img.src = dataUrl;
    img.alt = "";
    slot.replaceWith(img);
  }
}

/**
 * 画像の合計サイズをざっくり数える。設定画面で「どれくらい使っているか」を出す。
 * @returns {Promise<{count:number, bytes:number}>}
 */
export async function avatarUsage() {
  let db;
  try {
    db = await openDb();
  } catch {
    return { count: 0, bytes: 0 };
  }
  const all = await tx(db, "readonly", (store) => store.getAll());
  const list = all || [];
  return {
    count: list.length,
    // data URL の base64 部分は元の約 4/3 の長さ
    bytes: list.reduce((n, s) => n + Math.round(String(s).length * 0.75), 0),
  };
}
