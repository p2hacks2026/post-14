# web（Web アルバム）

Cloudflare Workers で配信する Web アルバムと管理画面です。写真は Raspberry Pi が Cloudflare R2 に上げたものを読みます。公開先は `https://album.osakana-biyori.online` で、入口は Cloudflare Access で守っています。

```text
web/
├── src/                    Worker（サーバー側）
│   ├── index.js            入口。URL ごとに振り分ける
│   ├── routes/
│   │   ├── album.js        /api/photos と /img/...（アルバム用）
│   │   └── admin.js        /api/admin/...（管理画面用、管理者だけ）
│   └── lib/
│       ├── storage.js      R2 の index.json と album-state.json の読み書き
│       ├── auth.js         管理者かどうかの確認
│       └── http.js         レスポンスを作る部品
├── public/                 ブラウザに返すページ
│   ├── index.html          アルバム
│   ├── app.js              ページの組み立て、新しい写真の追加、拡大表示
│   ├── layouts.js          表紙と9種類の見開きレイアウト
│   ├── album-config.js     タイトル、研究室名、ページに入れるフレーズ
│   ├── style.css
│   └── admin/              管理画面（/admin/）
├── scripts/
│   ├── deploy.sh           ログイン、R2 バケットの用意、デプロイ
│   └── seed-local.mjs      手元で撮った写真をローカルの R2 に入れる
├── wrangler.jsonc          Worker の設定（R2、ドメイン、管理者のメールアドレス）
└── package.json
```

## API

| URL | 中身 |
| --- | --- |
| `GET /api/photos` | アルバムに載せる写真の一覧。管理画面で隠した写真は除く |
| `GET /img/photos/<key>`、`/img/thumbs/<key>` | R2 の写真とサムネイル |
| `GET /api/admin/photos` | 全部の写真と、隠した写真の一覧（管理者だけ） |
| `POST /api/admin/hide` | 写真を隠す・戻す。`{"key": "...", "hidden": true}`（管理者だけ） |

それ以外の URL は `public/` のファイルを返します。

## R2 に置いているもの

```text
photos/2026/12/12/20261212_134012_p2_s287.jpg   p は笑顔の人数、s は点数×100
thumbs/2026/12/12/20261212_134012_p2_s287.jpg   長辺400px
index.json                                       写真の一覧（新しい順、Pi が書く）
album-state.json                                 隠した写真の一覧（管理画面が書く）
```

写真を隠しても R2 から消えるわけではないので、管理画面からいつでも戻せます。

## 手元で動かす

```bash
cd web
npm install
npm run seed      # ../device/data の写真をローカルの R2 に入れる
npx wrangler dev  # http://localhost:8787 、管理画面は /admin/
```

手元で管理画面を使うには、`web/.dev.vars` に `LOCAL_ADMIN=1` と書いておきます。このファイルはリポジトリにもデプロイにも含まれません。

## デプロイ

```bash
bash web/scripts/deploy.sh
```

初回は `wrangler.jsonc` の `ADMIN_EMAILS` が空なので、管理者のメールアドレスを聞かれます。Cloudflare Access の設定は [docs/setup.md](../docs/setup.md) にまとめています。

## 見た目を変えたいとき

タイトルや研究室名、ページに入れる英語のフレーズは `public/album-config.js` だけで変えられます。レイアウトを足すときは `public/layouts.js` に1つ追加すれば、ページの順番に自動で入ります。
