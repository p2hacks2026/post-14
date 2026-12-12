// 手元で撮った写真を、wrangler dev 用のローカル R2 に入れて、アルバムをプレビューする。
//   node scripts/seed-local.mjs            （既定で device/data を読む）
//   node scripts/seed-local.mjs /path/to/data
// data/pending と data/uploaded の .json を集めて、写真・サムネイル・index.json を入れる。
import { execFileSync } from "node:child_process";
import { readdirSync, readFileSync, statSync, writeFileSync, existsSync } from "node:fs";
import { join, resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { tmpdir } from "node:os";

const here = dirname(fileURLToPath(import.meta.url));
const dataDir = resolve(process.argv[2] || join(here, "..", "..", "device", "data"));

function walk(dir) {
  if (!existsSync(dir)) return [];
  return readdirSync(dir).flatMap((name) => {
    const p = join(dir, name);
    return statSync(p).isDirectory() ? walk(p) : [p];
  });
}

const metas = [...walk(join(dataDir, "pending")), ...walk(join(dataDir, "uploaded"))]
  .filter((p) => p.endsWith(".json"));

if (!metas.length) {
  console.log(`写真が見つかりません: ${dataDir}/pending, ${dataDir}/uploaded`);
  process.exit(0);
}

const put = (key, file, type) =>
  execFileSync("npx", ["wrangler", "r2", "object", "put", `smile-album/${key}`, "--file", file,
    "--content-type", type, "--local"], { cwd: join(here, ".."), stdio: "ignore" });

const index = [];
for (const m of metas) {
  const meta = JSON.parse(readFileSync(m, "utf8"));
  const base = m.slice(0, -".json".length);
  const photo = `${base}.jpg`, thumb = `${base}.thumb.jpg`;
  if (!existsSync(photo)) continue;
  process.stdout.write(`入れています: ${meta.key}\n`);
  put(`photos/${meta.key}`, photo, "image/jpeg");
  if (existsSync(thumb)) put(`thumbs/${meta.key}`, thumb, "image/jpeg");
  index.push(meta);
}
index.sort((a, b) => b.takenAt.localeCompare(a.takenAt));
const tmp = join(tmpdir(), "smile-album-index.json");
writeFileSync(tmp, JSON.stringify(index));
put("index.json", tmp, "application/json");
console.log(`\n${index.length} 枚入れました。npx wrangler dev を起動して http://localhost:8787 を開いてください`);
