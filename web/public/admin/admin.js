// 管理画面：写真ごとにアルバムへ表示するか隠すかを切り替える。
const list = document.getElementById("list");
const summary = document.getElementById("summary");
const toastEl = document.getElementById("toast");

let photos = [];          // 古い順
let hidden = new Set();
let filter = "all";

function toast(msg, isError = false) {
  toastEl.textContent = msg;
  toastEl.classList.toggle("error", isError);
  toastEl.hidden = false;
  clearTimeout(toast.t);
  toast.t = setTimeout(() => (toastEl.hidden = true), 2200);
}

async function load() {
  const res = await fetch("/api/admin/photos", { cache: "no-cache" });
  if (res.status === 403) {
    list.innerHTML = '<p class="empty">この画面を使う権限がありません。</p>';
    return;
  }
  if (!res.ok) {
    list.innerHTML = `<p class="empty">読み込めませんでした（${res.status}）</p>`;
    return;
  }
  const data = await res.json();
  photos = data.photos.sort((a, b) => a.takenAt.localeCompare(b.takenAt));
  hidden = new Set(data.hidden);
  render();
}

function render() {
  const shownCount = photos.filter((p) => !hidden.has(p.key)).length;
  summary.textContent = `表示中 ${shownCount} 枚 ／ 非表示 ${photos.length - shownCount} 枚`;

  const visible = photos.filter((p) =>
    filter === "all" ? true : filter === "shown" ? !hidden.has(p.key) : hidden.has(p.key));
  if (!visible.length) {
    list.innerHTML = `<p class="empty">${photos.length ? "該当する写真はありません" : "まだ写真がありません"}</p>`;
    return;
  }

  // アルバムでの並び順（表示中の写真の何枚目か）を出しておく
  const order = new Map();
  let n = 0;
  for (const p of photos) if (!hidden.has(p.key)) order.set(p.key, ++n);

  const byDay = new Map();
  for (const p of visible) {
    const day = p.takenAt.slice(0, 10);
    if (!byDay.has(day)) byDay.set(day, []);
    byDay.get(day).push(p);
  }

  list.replaceChildren(...[...byDay].map(([day, items]) => {
    const sec = document.createElement("section");
    const h = document.createElement("h2");
    h.textContent = day.replaceAll("-", ".");
    const grid = document.createElement("div");
    grid.className = "grid";
    for (const p of items) grid.appendChild(card(p, order.get(p.key)));
    sec.append(h, grid);
    return sec;
  }));
}

function card(p, no) {
  const isHidden = hidden.has(p.key);
  const b = document.createElement("button");
  b.type = "button";
  b.className = "card" + (isHidden ? " is-hidden" : "");
  b.setAttribute("aria-pressed", String(!isHidden));
  b.title = isHidden ? "クリックでアルバムに戻す" : "クリックでアルバムから隠す";
  const people = p.people > 1 ? `${p.people}人` : "1人";
  b.innerHTML = `
    <img loading="lazy" src="/img/thumbs/${p.key}" alt="">
    <span class="badge">${isHidden ? "非表示" : `No.${no}`}</span>
    <span class="meta">${p.takenAt.slice(11, 16)}　${people}</span>`;
  b.addEventListener("click", () => toggle(p, b));
  return b;
}

async function toggle(p, el) {
  const toHidden = !hidden.has(p.key);
  el.disabled = true;
  try {
    const res = await fetch("/api/admin/hide", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ key: p.key, hidden: toHidden }),
    });
    if (!res.ok) throw new Error(res.status);
    hidden = new Set((await res.json()).hidden);
    render();
    toast(toHidden ? "アルバムから隠しました" : "アルバムに戻しました");
  } catch (e) {
    el.disabled = false;
    toast(`保存できませんでした（${e.message}）`, true);
  }
}

document.querySelectorAll(".tabs button").forEach((btn) => {
  btn.addEventListener("click", () => {
    filter = btn.dataset.filter;
    document.querySelectorAll(".tabs button").forEach((b) => b.classList.toggle("on", b === btn));
    render();
  });
});

load();
