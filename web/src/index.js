// !frame の Web アルバム（Cloudflare Worker）
//
//   /api/photos                         … アルバムに載せる写真の一覧        routes/album.js
//   /img/photos/<key>, /img/thumbs/<key> … R2 の画像                         routes/album.js
//   /api/admin/*                        … 管理画面の API（管理者だけ）      routes/admin.js
//   それ以外                             … public/ のページ（アルバムと /admin/ の管理画面）
//
// アクセス制限は Cloudflare Access で掛ける。album.osakana-biyori.online 全体はメンバー、
// /admin と /api/admin はさらに管理者だけ。Worker 側でも ADMIN_EMAILS で管理者を確認する。

import { handleAdmin } from "./routes/admin.js";
import { getImage, listPhotos } from "./routes/album.js";

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const path = url.pathname;

    if (path.startsWith("/api/admin/")) return handleAdmin(request, env, path);

    if (request.method !== "GET" && request.method !== "HEAD") {
      return new Response("Method Not Allowed", { status: 405 });
    }
    if (path === "/api/photos") return listPhotos(env);
    if (path.startsWith("/img/")) return getImage(request, env, path);
    if (path === "/admin") return Response.redirect(new URL("/admin/", url).toString(), 301);

    return env.ASSETS.fetch(request);
  },
};
