// @ts-check
/**
 * 起動・ハッシュルーティング・イベント委譲。
 *
 * ここが **new Date() を呼ぶ唯一の場所**。ロジック側（anniversary.js）には
 * today を引数で渡し続ける。おかげでどの日付でも決定論的にテストできる。
 *
 * 画面遷移をハッシュにしているのは、iOS のホーム画面アプリで通常のリンクを
 * 踏むと Safari が別で開いて全画面が抜けてしまうため。
 */

import { loadFrom, saveTo, importInto, parseDoc, KEY, BAK, PRE_IMPORT } from "./storage.js";
import { mergeDocs } from "./merge.js";
import { buildOccurrences } from "./anniversary.js";
import { esc } from "./dom.js";
import { renderHome } from "./views/home.js";
import { renderPeople } from "./views/people.js";
import { renderCalendar } from "./views/calendar.js";
import {
  renderPersonEdit,
  collectPersonForm,
  setPendingAvatar,
  takePendingAvatar,
  splitList,
  setThisYear,
} from "./views/person_edit.js";
import {
  hydrateAvatars,
  shrinkToDataUrl,
  putAvatar,
  deleteAvatar,
  initialOf,
} from "./avatars.js";
import { renderSettings, exportText } from "./views/settings.js";

const backend = window.localStorage;

const state = {
  doc: null,
  loadError: null,
  rescued: null,
};

/** 端末のローカル日付を「今日」の正とする。UTC には変換しない。 */
function today() {
  const n = new Date();
  return { y: n.getFullYear(), m: n.getMonth() + 1, d: n.getDate() };
}

function nowIso() {
  return new Date().toISOString();
}

export function save() {
  saveTo(backend, state.doc);
}

const TABS = [
  ["home", "#/home", "home", "ホーム"],
  ["people", "#/people", "people", "名簿"],
  ["calendar", "#/calendar", "calendar", "カレンダー"],
  ["settings", "#/settings", "settings", "設定"],
];

function renderTabbar(active) {
  return TABS.map(
    ([key, href, icon, label]) =>
      `<a class="${key === active ? "on" : ""}" href="${href}">` +
      `<span class="ic i i-${icon}"></span>${label}</a>`
  ).join("");
}

function parseRoute() {
  const raw = location.hash.replace(/^#/, "") || "/home";
  const parts = raw.split("/").filter(Boolean);
  return { name: parts[0] || "home", param: parts[1] || null };
}

function render() {
  const route = parseRoute();
  const view = document.getElementById("view");
  const tabbar = document.getElementById("tabbar");
  const sub = document.getElementById("topsub");
  if (!view || !tabbar || !sub) return;

  let html = "";
  let activeTab = route.name;

  if (route.name === "person") {
    activeTab = "people";
    const person = route.param === "new"
      ? null
      : state.doc.people.find((p) => p.id === route.param) || null;
    html = renderPersonEdit(person, allTags());
  } else if (route.name === "people") {
    html = renderPeople(state.doc, today());
  } else if (route.name === "calendar") {
    html = renderCalendar(state.doc, today(), Number(route.param) || null);
  } else if (route.name === "settings") {
    html = renderSettings(state.doc);
  } else {
    html = renderHome(state.doc, today(), state.loadError, state.rescued, isInstalled());
  }

  view.innerHTML = html;
  tabbar.innerHTML = renderTabbar(activeTab);

  sub.textContent = topSubtitle();

  // 画面の組み立ては同期のまま。画像だけあとから被せる。
  hydrateAvatars(view);

  const share = document.getElementById("share-url");
  if (share) share.value = location.origin + location.pathname;

  window.scrollTo(0, 0);
}

const WEEKDAYS = "日月火水木金土";

/**
 * ヘッダーの副題。
 *
 * 「4人を登録中」は数を数えているだけで役に立たなかった。
 * どの画面にいても効く情報として、今日の日付と次のお祝いを出す。
 */
function topSubtitle() {
  const t = today();
  const date = `${t.m}月${t.d}日(${WEEKDAYS[new Date(t.y, t.m - 1, t.d).getDay()]})`;

  const people = state.doc.people.filter((p) => !p.archived);
  if (!people.length) return `${date} · まだ誰も登録されていません`;

  const items = buildOccurrences(people, t, state.doc.settings);
  if (!items.length) return `${date} · 記念日はまだありません`;

  const next = items[0];
  const n = next.occ.daysUntil;
  const when = n === 0 ? "今日" : n === 1 ? "明日" : `あと${n}日`;
  return `${date} · 次は ${next.person.name}（${when}）`;
}

/** ホーム画面のアイコンから起動しているか。使い方の書き分けに使う。 */
function isInstalled() {
  return (
    window.matchMedia("(display-mode: standalone)").matches ||
    window.navigator.standalone === true
  );
}

/** 既に使われているタグを、よく使う順に並べて返す。 */
function allTags() {
  const counts = new Map();
  for (const person of state.doc.people) {
    for (const tag of person.tags || []) counts.set(tag, (counts.get(tag) || 0) + 1);
  }
  return [...counts.entries()]
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], "ja"))
    .map(([tag]) => tag);
}

/* --- 操作 --- */

function newId(prefix) {
  const rand = crypto.randomUUID ? crypto.randomUUID() : String(Math.random()).slice(2);
  return `${prefix}_${rand.replace(/-/g, "").slice(0, 12)}`;
}

function savePerson() {
  const form = collectPersonForm();
  if (form.error) {
    const box = document.getElementById("formerr");
    if (box) box.textContent = form.error;
    return;
  }

  const existing = state.doc.people.find((p) => p.id === form.person.id);
  const before = existing ? existing.anniversaries || [] : [];

  form.person.anniversaries = form.person.anniversaries.map((a) => {
    const old = a.id ? before.find((o) => o.id === a.id) : null;
    return {
      ...a,
      id: a.id || newId("a"),
      // フォームは「祝った」記録を持っていないので、編集で消さないよう引き継ぐ
      lastCelebratedYear: old ? old.lastCelebratedYear : null,
    };
  });

  let saved;
  if (existing) {
    Object.assign(existing, form.person, { id: existing.id, updatedAt: nowIso() });
    saved = existing;
  } else {
    saved = {
      ...form.person,
      id: newId("p"),
      createdAt: nowIso(),
      updatedAt: nowIso(),
    };
    state.doc.people.push(saved);
  }
  save();

  // 新規追加のときは保存まで id が決まらないので、画像はここで書き込む
  const held = takePendingAvatar();
  if (held === "") deleteAvatar(saved.id);
  else if (held) putAvatar(saved.id, held);

  location.hash = "#/home";
}

function deletePerson(id) {
  const person = state.doc.people.find((p) => p.id === id);
  if (!person) return;
  if (!confirm(`「${person.name}」を消します。元に戻せません。よろしいですか？`)) return;
  state.doc.people = state.doc.people.filter((p) => p.id !== id);
  save();
  deleteAvatar(id); // 本体を消したら画像も残さない
  location.hash = "#/home";
}

function toggleCelebrated(el) {
  const person = state.doc.people.find((p) => p.id === el.dataset.person);
  const anniv = person && person.anniversaries.find((a) => a.id === el.dataset.anniv);
  if (!anniv) return;
  // 「今年ぶんを祝ったか」なので、対象の年はボタン自身が持っている
  const year = Number(el.dataset.year);
  anniv.lastCelebratedYear = anniv.lastCelebratedYear === year ? null : year;
  save();
  render();
}

/* --- 起動 --- */

function ioBox() {
  return /** @type {HTMLTextAreaElement|null} */ (document.getElementById("io-text"));
}

function ioMsg(text) {
  const el = document.getElementById("io-msg");
  if (el) el.textContent = text;
}

const ACTIONS = {
  "save-person": () => savePerson(),
  "delete-person": (el) => deletePerson(el.dataset.id),
  celebrate: (el) => toggleCelebrated(el),

  "add-anniv": () => {
    const list = document.getElementById("annivs");
    const tpl = document.getElementById("anniv-template");
    if (list && tpl) list.insertAdjacentHTML("beforeend", tpl.textContent || "");
  },
  "remove-anniv": (el) => {
    const row = el.closest(".anniv-row");
    if (row) row.remove();
  },

  "add-link": () => {
    const list = document.getElementById("links");
    const tpl = document.getElementById("link-template");
    if (list && tpl) list.insertAdjacentHTML("beforeend", tpl.textContent || "");
  },
  "remove-link": (el) => {
    const row = el.closest(".link-row");
    if (row) row.remove();
  },

  "dismiss-guide": () => {
    state.doc.settings.guideDismissed = true;
    save();
    render();
  },

  "show-guide": () => {
    state.doc.settings.guideDismissed = false;
    save();
    location.hash = "#/home";
  },

  "copy-url": async () => {
    // 起動時の ?query や #hash を落として、人に渡せる形にする
    const url = location.origin + location.pathname;
    const box = document.getElementById("share-url");
    const msg = document.getElementById("share-msg");
    if (box) box.value = url;
    try {
      await navigator.clipboard.writeText(url);
      if (msg) msg.textContent = "コピーしました。";
    } catch {
      if (box) {
        box.focus();
        box.select();
      }
      if (msg) msg.textContent = "コピーできなかったので選択しました。長押しでコピーしてください。";
    }
  },

  "toggle-tag": (el) => {
    const input = /** @type {HTMLInputElement|null} */ (document.getElementById("p-tags"));
    if (!input) return;
    const tag = el.dataset.tag;
    const current = splitList(input.value);
    const next = current.includes(tag)
      ? current.filter((t) => t !== tag)
      : [...current, tag];
    input.value = next.join("、");
    el.classList.toggle("on", next.includes(tag));
  },

  "pick-avatar": () => {
    const file = document.getElementById("avatar-file");
    if (file) /** @type {HTMLInputElement} */ (file).click();
  },

  "clear-avatar": () => {
    setPendingAvatar(""); // 空文字は「消す」の意思表示
    showAvatarPreview(null);
  },

  "export-text": () => {
    const box = ioBox();
    if (!box) return;
    box.value = exportText(state.doc);
    state.doc.settings.lastBackupAt = nowIso();
    save();
    ioMsg(`${state.doc.people.length}人ぶんを書き出しました。この文字を全部コピーして残してください。`);
  },

  "copy-text": async () => {
    const box = ioBox();
    if (!box || !box.value) {
      ioMsg("先に「文字で書き出す」を押してください。");
      return;
    }
    try {
      await navigator.clipboard.writeText(box.value);
      ioMsg("コピーしました。");
    } catch {
      // 権限が下りない環境向け。選択状態にして手動コピーしてもらう
      box.focus();
      box.select();
      ioMsg("コピーできなかったので選択しました。長押しでコピーしてください。");
    }
  },

  "import-text": () => {
    const box = ioBox();
    if (!box || !box.value.trim()) {
      ioMsg("上の欄に、書き出した文字を貼り付けてください。");
      return;
    }
    const before = state.doc.people.length;
    if (before > 0 && !confirm(`今の${before}人を消して入れ替えます。よろしいですか？`)) return;

    const result = importInto(backend, box.value);
    if (!result.ok) {
      ioMsg(`読み込めませんでした。${result.error}`);
      return;
    }
    boot();
    ioMsg(`入れ替えました。${before}人 → ${state.doc.people.length}人`);
  },

  "merge-text": () => {
    const box = ioBox();
    if (!box || !box.value.trim()) {
      ioMsg("上の欄に、書き出した文字を貼り付けてください。");
      return;
    }

    // 検証を全部通ってから書く。途中で失敗しても今のデータには触れない。
    let incoming;
    try {
      incoming = parseDoc(box.value);
    } catch (e) {
      ioMsg(`読み込めませんでした。${(e && e.message) ?? e}`);
      return;
    }

    const { doc, report } = mergeDocs(state.doc, incoming);
    backend.setItem(PRE_IMPORT, backend.getItem(KEY) || "");
    state.doc = doc;
    save();
    render(); // 設定画面を組み直してから、その上に結果を書く

    // 黙って成功したことにしない。何が起きたか必ず伝える。
    let msg = `合体しました。追加 ${report.added}人 / 更新 ${report.updated}人 / 変更なし ${report.unchanged}人`;
    if (report.sameName.length) {
      msg += `　⚠ 同じ名前の人がいます（別人として残しました）: ${report.sameName.join("、")}`;
    }
    ioMsg(msg);
  },

  "undo-import": () => {
    const snapshot = backend.getItem(PRE_IMPORT);
    if (snapshot == null) {
      ioMsg("戻せる取り込みがありません。");
      return;
    }
    if (!confirm("取り込む前の状態に戻します。よろしいですか？")) return;
    backend.setItem(KEY, snapshot);
    backend.removeItem(PRE_IMPORT);
    boot();
    ioMsg(`戻しました。${state.doc.people.length}人`);
  },

  "refresh-app": async () => {
    // 「直したのに iPhone では古い画面のまま」から抜け出すための保険
    if ("caches" in window) {
      const keys = await caches.keys();
      await Promise.all(keys.map((k) => caches.delete(k)));
    }
    if ("serviceWorker" in navigator) {
      const regs = await navigator.serviceWorker.getRegistrations();
      await Promise.all(regs.map((r) => r.unregister()));
    }
    location.reload();
  },

  wipe: () => {
    if (!confirm(`${state.doc.people.length}人ぶんのデータを全部消します。元に戻せません。`)) return;
    if (!confirm("本当に消しますか？ 書き出して残していない場合、二度と戻りません。")) return;
    backend.removeItem(KEY);
    backend.removeItem(BAK);
    boot();
  },
};

/** 編集画面の丸い枠を、選んだ画像 / 頭文字 に差し替える。 */
function showAvatarPreview(dataUrl) {
  const slot = document.getElementById("avatar-slot");
  if (!slot) return;

  if (dataUrl) {
    const img = document.createElement("img");
    img.className = "avatar big";
    img.id = "avatar-slot";
    img.src = dataUrl;
    img.alt = "";
    slot.replaceWith(img);
    return;
  }

  const span = document.createElement("span");
  span.className = "avatar big blank";
  span.id = "avatar-slot";
  const nameEl = /** @type {HTMLInputElement|null} */ (document.getElementById("p-name"));
  span.textContent = initialOf(nameEl ? nameEl.value : "");
  slot.replaceWith(span);
}

// 画像が選ばれたら、その場で縮めて見た目に反映する（保存は「保存する」を押したとき）
document.addEventListener("change", async (e) => {
  const target = /** @type {HTMLInputElement} */ (e.target);
  if (!target || target.id !== "avatar-file" || !target.files || !target.files[0]) return;
  const box = document.getElementById("formerr");
  try {
    const dataUrl = await shrinkToDataUrl(target.files[0]);
    setPendingAvatar(dataUrl);
    showAvatarPreview(dataUrl);
    if (box) box.textContent = "";
  } catch (err) {
    if (box) box.textContent = `画像を読み込めませんでした。${(err && err.message) ?? ""}`;
  }
  target.value = "";
});

// 数百件のカードでもリスナーは1個で済ませる（haishin-navi の流儀）
document.addEventListener("click", (e) => {
  const el = /** @type {HTMLElement} */ (e.target).closest("[data-act]");
  if (!el) return;
  const act = ACTIONS[el.dataset.act];
  if (!act) return;
  e.preventDefault();
  act(el);
});

window.addEventListener("hashchange", render);

function boot() {
  setThisYear(today().y);
  const loaded = loadFrom(backend);
  state.doc = loaded.doc;
  state.loadError = loaded.error;
  state.rescued = loaded.rescued;
  render();
}

boot();

// オフラインで起動できるようにする。通知には一切使わない。
if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("./sw.js").catch(() => {
      // file:// で開いた等。オフライン対応が無いだけでアプリ自体は動く
    });
  });
}

// 設定画面などから使う
window.oiwai = { state, save, render, esc };
