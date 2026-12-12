// 笑顔アルバム Worker
//   /api/photos             … アルバムに載せる写真の一覧（隠した写真を除く）
//   /img/photos/<key>, /img/thumbs/<key> … R2 の画像を返す
//   /api/admin/photos       … 管理用：全写真と、隠した写真の一覧
//   /api/admin/hide (POST)  … 管理用：写真を隠す／戻す  {"key": "...", "hidden": true}
//   それ以外               … public/ の静的ファイル（アルバムのページ、/admin/ の管理画面）
//
// アクセス制限は Cloudflare Access で掛ける。album.osakana-biyori.online 全体はメンバー、
// /admin と /api/admin はさらに管理者だけ。Worker 側でも ADMIN_EMAILS で管理者を確認する。

const KEY_RE = /^(photos|thumbs)\/\d{4}\/\d{2}\/\d{2}\/[\w-]+\.jpg$/;
const PHOTO_KEY_RE = /^\d{4}\/\d{2}\/\d{2}\/[\w-]+\.jpg$/;
const STATE_KEY = "album-state.json";

const json = (obj, status = 200) =>
  new Response(JSON.stringify(obj), {
    status,
    headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "private, no-cache" },
  });

async function readJson(env, key, fallback) {
  const obj = await env.BUCKET.get(key);
  if (!obj) return fallback;
  try {
    return await obj.json();
  } catch {
    return fallback;
  }
}

async function readState(env) {
  const s = await readJson(env, STATE_KEY, {});
  return { hidden: Array.isArray(s.hidden) ? s.hidden : [] };
}

function isAdmin(request, env) {
  // 手元の wrangler dev では .dev.vars の LOCAL_ADMIN=1 で管理画面を使える（デプロイには含まれない）
  if (env.LOCAL_ADMIN === "1") return true;
  const email = (request.headers.get("Cf-Access-Authenticated-User-Email") || "").toLowerCase();
  const admins = (env.ADMIN_EMAILS || "").toLowerCase().split(",").map((s) => s.trim()).filter(Boolean);
  return Boolean(email) && admins.includes(email);
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const path = url.pathname;

    // ---- 管理用 ----
    if (path.startsWith("/api/admin/")) {
      if (!isAdmin(request, env)) return json({ error: "forbidden" }, 403);

      if (path === "/api/admin/photos" && request.method === "GET") {
        const [photos, state] = await Promise.all([readJson(env, "index.json", []), readState(env)]);
        return json({ photos, hidden: state.hidden });
      }

      if (path === "/api/admin/hide" && request.method === "POST") {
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
        const state = await readState(env);
        const hidden = new Set(state.hidden);
        for (const k of keys) {
          if (body.hidden) hidden.add(k);
          else hidden.delete(k);
        }
        const next = { hidden: [...hidden].sort(), updatedAt: new Date().toISOString() };
        await env.BUCKET.put(STATE_KEY, JSON.stringify(next), {
          httpMetadata: { contentType: "application/json" },
        });
        return json({ hidden: next.hidden });
      }

      return json({ error: "not found" }, 404);
    }

    if (request.method !== "GET" && request.method !== "HEAD") {
      return new Response("Method Not Allowed", { status: 405 });
    }

    // ---- アルバム ----
    if (path === "/api/photos") {
      const [photos, state] = await Promise.all([readJson(env, "index.json", []), readState(env)]);
      const hidden = new Set(state.hidden);
      return json(photos.filter((p) => !hidden.has(p.key)));
    }

    if (path.startsWith("/img/")) {
      const key = decodeURIComponent(path.slice("/img/".length));
      if (!KEY_RE.test(key)) {
        return new Response("Not Found", { status: 404 });
      }
      const obj = await env.BUCKET.get(key, { onlyIf: request.headers });
      if (obj === null) {
        return new Response("Not Found", { status: 404 });
      }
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

    if (path === "/admin") {
      return Response.redirect(new URL("/admin/", url).toString(), 301);
    }

    return env.ASSETS.fetch(request);
  },
};
