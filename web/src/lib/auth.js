// 管理者かどうかの確認
//
// 入口の制限は Cloudflare Access で掛けていて、ログインした人のメールアドレスが
// Cf-Access-Authenticated-User-Email ヘッダーで届く。それが ADMIN_EMAILS に入っていれば管理者。

export function isAdmin(request, env) {
  // 手元の wrangler dev では .dev.vars の LOCAL_ADMIN=1 で管理画面を使える（デプロイには含まれない）
  if (env.LOCAL_ADMIN === "1") return true;
  const email = (request.headers.get("Cf-Access-Authenticated-User-Email") || "").toLowerCase();
  const admins = (env.ADMIN_EMAILS || "").toLowerCase().split(",").map((s) => s.trim()).filter(Boolean);
  return Boolean(email) && admins.includes(email);
}
