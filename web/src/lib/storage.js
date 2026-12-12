// R2 に置いているデータの読み書き
//   index.json        … Raspberry Pi が上げる写真の一覧（新しい順）
//   album-state.json  … 管理画面で隠した写真の一覧

export const INDEX_KEY = "index.json";
export const STATE_KEY = "album-state.json";

// 画像のキー（photos/2026/12/12/xxx.jpg か thumbs/...）
export const IMAGE_KEY_RE = /^(photos|thumbs)\/\d{4}\/\d{2}\/\d{2}\/[\w-]+\.jpg$/;
// 写真を指すキー（2026/12/12/xxx.jpg）。index.json の key と同じ形
export const PHOTO_KEY_RE = /^\d{4}\/\d{2}\/\d{2}\/[\w-]+\.jpg$/;

async function readJson(env, key, fallback) {
  const obj = await env.BUCKET.get(key);
  if (!obj) return fallback;
  try {
    return await obj.json();
  } catch {
    return fallback;
  }
}

export const readPhotos = (env) => readJson(env, INDEX_KEY, []);

export async function readState(env) {
  const s = await readJson(env, STATE_KEY, {});
  return { hidden: Array.isArray(s.hidden) ? s.hidden : [] };
}

export async function writeHidden(env, hidden) {
  const next = { hidden: [...hidden].sort(), updatedAt: new Date().toISOString() };
  await env.BUCKET.put(STATE_KEY, JSON.stringify(next), {
    httpMetadata: { contentType: "application/json" },
  });
  return next;
}
