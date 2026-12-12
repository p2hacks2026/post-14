// アルバムのページが使う API

import { json, notFound } from "../lib/http.js";
import { IMAGE_KEY_RE, readPhotos, readState } from "../lib/storage.js";

// GET /api/photos … アルバムに載せる写真の一覧（管理画面で隠した写真を除く）
export async function listPhotos(env) {
  const [photos, state] = await Promise.all([readPhotos(env), readState(env)]);
  const hidden = new Set(state.hidden);
  return json(photos.filter((p) => !hidden.has(p.key)));
}

// GET /img/photos/<key>, /img/thumbs/<key> … R2 の画像を返す
export async function getImage(request, env, path) {
  const key = decodeURIComponent(path.slice("/img/".length));
  if (!IMAGE_KEY_RE.test(key)) return notFound();

  const obj = await env.BUCKET.get(key, { onlyIf: request.headers });
  if (obj === null) return notFound();

  const headers = new Headers();
  obj.writeHttpMetadata(headers);
  headers.set("ETag", obj.httpEtag);
  // 写真は一度上がったら変わらないので長めにキャッシュ（Access の後ろなので private）
  headers.set("Cache-Control", "private, max-age=604800, immutable");
  if (!("body" in obj)) {
    return new Response(null, { status: 304, headers });
  }
  if (!headers.has("Content-Type")) headers.set("Content-Type", "image/jpeg");
  return new Response(request.method === "HEAD" ? null : obj.body, { headers });
}
