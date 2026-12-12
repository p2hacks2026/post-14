// Smile Album：撮られた順に、見開きページの写真枠を埋めていく。
import { COVER, LAYOUTS } from "/layouts.js";
import { ALBUM } from "/album-config.js";

const W = 628, H = 318;            // レイアウト座標の基準（Canva サムネイルのサイズ）
const REFRESH_MS = 60 * 1000;
const BIG_SLOT = 0.06;             // 見開きのこの割合より大きい枠には元画像を使う

const book = document.getElementById("book");
const pager = document.getElementById("pager");
const countEl = document.getElementById("count");
const toast = document.getElementById("toast");
const viewer = document.getElementById("viewer");

let photos = [];        // 古い順
let pages = [];
let current = -1;       // 表示中のページ番号（0 = 表紙）
let lastJson = "";
let knownKeys = new Set();

// ---------- データ ----------
async function load() {
  try {
    const res = await fetch("/api/photos", { cache: "no-cache" });
    if (!res.ok) throw new Error(res.status);
    const text = await res.text();
    if (text === lastJson) return;
    lastJson = text;
    const list = JSON.parse(text).sort((a, b) => a.takenAt.localeCompare(b.takenAt));
    const fresh = list.filter((p) => !knownKeys.has(p.key));
    const firstLoad = knownKeys.size === 0 && current < 0;
    photos = list;
    knownKeys = new Set(list.map((p) => p.key));
    pages = buildPages(photos);
    countEl.textContent = photos.length ? `笑顔 ${photos.length} 枚` : "まだ写真がありません";

    if (firstLoad) {
      show(latestPage(), { animate: false });
    } else if (fresh.length) {
      const target = latestPage();
      if (current === target || (current === target - 1 && !pageHasEmpty(current))) {
        // 同じページに増えるときはページをめくらず、新しい写真だけを動かす
        show(target, { animate: current !== target, highlight: new Set(fresh.map((p) => p.key)) });
      } else {
        show(current, { animate: false });
        toast.hidden = false;
      }
    } else {
      show(current, { animate: false });
    }
  } catch (e) {
    if (current < 0) {
      pages = buildPages([]);
      show(0, { animate: false });
      countEl.textContent = "写真を読み込めませんでした";
    }
  }
}

function slotCount(layout) {
  return layout.items.filter((it) => it.type === "slot").length;
}

function buildPages(list) {
  const out = [{ layout: COVER, photos: [], start: -1 }];
  let filled = 0;
  let i = 0;
  // 全レイアウトを一度は見せる＋常に空きの枠が1つ以上あるところまでページを作る
  while (i < LAYOUTS.length || filled < list.length + 1) {
    const layout = LAYOUTS[i % LAYOUTS.length];
    const n = slotCount(layout);
    out.push({ layout, photos: list.slice(filled, filled + n), start: filled });
    filled += n;
    i++;
  }
  return out;
}

function latestPage() {
  if (!photos.length) return 0;
  const last = photos.length - 1;
  return pages.findIndex((p, i) => i > 0 && last >= p.start && last < p.start + slotCount(p.layout));
}

function pageHasEmpty(i) {
  const p = pages[i];
  return i > 0 && p.photos.length < slotCount(p.layout);
}

// ---------- 描画 ----------
const pct = (v, base) => `${(v / base) * 100}%`;

function place(el, it) {
  el.style.left = pct(it.x0, W);
  el.style.top = pct(it.y0, H);
  el.style.width = pct(it.x1 - it.x0, W);
  el.style.height = pct(it.y1 - it.y0, H);
}

function fmtDate(iso, withYear = true) {
  const [y, m, d] = iso.slice(0, 10).split("-");
  return withYear ? `${y}.${m}.${d}` : `${m}.${d}`;
}

const WEEK = ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"];

// 「12.12 SAT」の形。そのページの最初の写真の日付（時間帯の前に付ける）
function dayText(list) {
  if (!list.length) return "";
  const [y, m, d] = list[0].takenAt.slice(0, 10).split("-").map(Number);
  const w = WEEK[new Date(y, m - 1, d).getDay()];
  return `${String(m).padStart(2, "0")}.${String(d).padStart(2, "0")} ${w}`;
}

// 同じ日なら「09:00 — 13:19」、日をまたぐなら「2026.12.12 — 12.14」
function rangeText(list) {
  if (!list.length) return "";
  const a = list[0].takenAt, b = list[list.length - 1].takenAt;
  if (a.slice(0, 10) === b.slice(0, 10)) {
    const t1 = a.slice(11, 16), t2 = b.slice(11, 16);
    return `${dayText(list)}   ${t1 === t2 ? t1 : `${t1} – ${t2}`}`;
  }
  return `${fmtDate(a)} – ${fmtDate(b, a.slice(0, 4) !== b.slice(0, 4))}`;
}

// 表紙用：撮影した期間
function periodText(list) {
  if (!list.length) return "";
  const a = list[0].takenAt, b = list[list.length - 1].takenAt;
  if (a.slice(0, 10) === b.slice(0, 10)) return fmtDate(a);
  return `${fmtDate(a)} – ${fmtDate(b, a.slice(0, 4) !== b.slice(0, 4))}`;
}

// 毎回同じ並びになる疑似乱数（点々の飾り用）
function rng(seed) {
  let s = seed >>> 0;
  return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296);
}

function makeDots(it, seed) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  const w = it.x1 - it.x0, h = it.y1 - it.y0;
  svg.setAttribute("viewBox", `0 0 ${w} ${h}`);
  svg.setAttribute("preserveAspectRatio", "none");
  svg.classList.add("dots");
  place(svg, it);
  const r = rng(seed);
  const n = it.dense ? 70 : 26;
  const size = it.dense ? 4.2 : 2.6;
  for (let i = 0; i < n; i++) {
    const c = document.createElementNS("http://www.w3.org/2000/svg", "circle");
    c.setAttribute("cx", (r() * w).toFixed(1));
    c.setAttribute("cy", (r() * h).toFixed(1));
    c.setAttribute("r", (size * (0.75 + r() * 0.5)).toFixed(2));
    c.setAttribute("class", it.dense ? "dot-soft" : "dot");
    svg.appendChild(c);
  }
  return svg;
}

function photoFor(page, slotIndex) {
  const L = page.layout;
  if (L === COVER) {
    const role = L.items.filter((it) => it.type === "slot")[slotIndex].role;
    if (!photos.length) return null;
    return role === "first" ? photos[0] : photos[photos.length - 1];
  }
  return page.photos[slotIndex] || null;
}

function renderPage(page, index, highlight) {
  const L = page.layout;
  const spread = document.createElement("div");
  spread.className = `spread layout-${L.name}`;
  spread.style.background = L.bg;

  let slotIndex = 0;
  let phraseIndex = 0;
  L.items.forEach((it, n) => {
    if (it.type === "panel") {
      const el = document.createElement("div");
      el.className = "panel";
      el.style.background = it.color;
      place(el, it);
      spread.appendChild(el);
    } else if (it.type === "dots") {
      spread.appendChild(makeDots(it, index * 97 + n * 13));
    } else if (it.type === "ring" || it.type === "disc") {
      const el = document.createElement("div");
      el.className = it.type;
      if (it.color) el.style.background = it.color;
      place(el, it);
      spread.appendChild(el);
    } else if (it.type === "text") {
      spread.appendChild(renderText(it, page, index, it.phrase ? phraseIndex++ : 0));
    } else if (it.type === "slot") {
      spread.appendChild(renderSlot(it, photoFor(page, slotIndex), highlight));
      slotIndex++;
    }
  });

  const fold = document.createElement("div");
  fold.className = "fold";
  spread.appendChild(fold);
  return spread;
}

function renderText(it, page, pageIndex, phraseIndex) {
  const el = document.createElement("div");
  el.className = `txt txt-${it.kind}` + (it.small ? " small" : "");
  let text = it.text || "";
  const phrases = ALBUM.phrases || [];
  if (it.phrase && phrases.length) text = phrases[(pageIndex - 1 + phraseIndex) % phrases.length];
  else if (it.config) text = ALBUM[it.config] || "";
  else if (it.range === "all") text = periodText(photos);
  else if (it.range === "page") text = periodText(page.photos);
  else if (it.count) text = page.photos.length ? `${page.photos.length} SMILES` : "";
  else if (it.kind === "range") text = rangeText(page.photos);
  if (it.kind === "tile") {
    place(el, it);
    el.innerHTML = `<span>${text || "&nbsp;"}</span>`;
  } else {
    el.style.left = pct(it.x, W);
    el.style.top = pct(it.y, H);
    el.textContent = text;
  }
  if (!text && it.kind !== "tile") el.hidden = true;
  return el;
}

function renderSlot(it, photo, highlight) {
  const el = document.createElement("div");
  el.className = "slot" + (it.shape === "circle" ? " circle" : "") + (it.frame ? " framed" : "");
  place(el, it);
  if (it.rot) el.style.transform = `rotate(${it.rot}deg)`;
  const inner = document.createElement("div");
  inner.className = "ph";
  if (photo) {
    const big = ((it.x1 - it.x0) * (it.y1 - it.y0)) / (W * H) > BIG_SLOT;
    const img = document.createElement("img");
    img.loading = "lazy";
    img.alt = `${photo.takenAt.slice(0, 16).replace("T", " ")} の笑顔`;
    img.src = `/img/${big ? "photos" : "thumbs"}/${photo.key}`;
    inner.appendChild(img);
    el.classList.add("filled");
    el.tabIndex = 0;
    el.addEventListener("click", () => openViewer(photo));
    el.addEventListener("keydown", (e) => { if (e.key === "Enter") openViewer(photo); });
    if (highlight && highlight.has(photo.key)) el.classList.add("new");
  } else {
    inner.classList.add("empty");
  }
  el.appendChild(inner);
  return el;
}

function show(i, { animate = true, highlight = null } = {}) {
  i = Math.max(0, Math.min(pages.length - 1, i));
  const dir = i > current ? "fwd" : "back";
  current = i;
  book.replaceChildren(renderPage(pages[i], i, highlight));
  if (animate) {
    book.classList.remove("turn-fwd", "turn-back");
    void book.offsetWidth;
    book.classList.add(`turn-${dir}`);
  }
  renderPager();
  document.getElementById("prev").disabled = i === 0;
  document.getElementById("next").disabled = i === pages.length - 1;
  if (i === latestPage()) toast.hidden = true;
}

function renderPager() {
  pager.replaceChildren(...pages.map((_, i) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "pip" + (i === current ? " on" : "") + (i > 0 && pages[i].photos.length ? " has" : "");
    b.setAttribute("aria-label", i === 0 ? "表紙" : `${i} ページ`);
    b.addEventListener("click", () => show(i));
    return b;
  }));
}

function openViewer(p) {
  document.getElementById("viewerImg").src = `/img/photos/${p.key}`;
  const who = p.people > 1 ? `${p.people} 人の笑顔` : "笑顔";
  document.getElementById("viewerCaption").textContent =
    `${p.takenAt.slice(0, 16).replace("T", " ")}　${who}`;
  viewer.showModal();
}

// ---------- 操作 ----------
document.getElementById("prev").onclick = () => show(current - 1);
document.getElementById("next").onclick = () => show(current + 1);
document.getElementById("toCover").onclick = () => show(0);
document.getElementById("toLatest").onclick = () => show(latestPage());
document.getElementById("toastGo").onclick = () => show(latestPage());
document.addEventListener("keydown", (e) => {
  if (viewer.open) return;
  if (e.key === "ArrowRight") show(current + 1);
  if (e.key === "ArrowLeft") show(current - 1);
});
let touchX = null;
book.addEventListener("touchstart", (e) => { touchX = e.touches[0].clientX; }, { passive: true });
book.addEventListener("touchend", (e) => {
  if (touchX === null) return;
  const dx = e.changedTouches[0].clientX - touchX;
  if (Math.abs(dx) > 50) show(current + (dx < 0 ? 1 : -1));
  touchX = null;
});

load();
setInterval(load, REFRESH_MS);
// タブに戻ってきたときもすぐ読み直す
document.addEventListener("visibilitychange", () => { if (!document.hidden) load(); });
