// 管理画面が使う API（管理者だけ）
//   GET  /api/admin/photos … 全写真と、隠した写真の一覧
//   POST /api/admin/hide   … 写真を隠す／戻す  {"key": "...", "hidden": true} または {"keys": [...], "hidden": false}

import { isAdmin } from "../lib/auth.js";
import { json } from "../lib/http.js";
import { PHOTO_KEY_RE, readPhotos, readState, writeHidden } from "../lib/storage.js";

async function listAll(env) {
  const [photos, state] = await Promise.all([readPhotos(env), readState(env)]);
  return json({ photos, hidden: state.hidden });
}

async function setHidden(request, env) {
  let body;
  try {
    body = await request.json();
  } catch {
    return json({ error: "bad json" }, 400);
  }
  const keys = Array.isArray(body.keys) ? body.keys : [body.key];
  if (!keys.length || !keys.every((k) => typeof k === "string" && PHOTO_KEY_RE.test(k))) {
    return json({ error: "bad key" }, 400);
  }
  const hidden = new Set((await readState(env)).hidden);
  for (const k of keys) {
    if (body.hidden) hidden.add(k);
    else hidden.delete(k);
  }
  const next = await writeHidden(env, hidden);
  return json({ hidden: next.hidden });
}

export async function handleAdmin(request, env, path) {
  if (!isAdmin(request, env)) return json({ error: "forbidden" }, 403);
  if (path === "/api/admin/photos" && request.method === "GET") return listAll(env);
  if (path === "/api/admin/hide" && request.method === "POST") return setHidden(request, env);
  return json({ error: "not found" }, 404);
}
