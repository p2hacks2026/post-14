// 見開きページのレイアウト定義。
// Canva の見開き型テンプレート（628x318 のサムネイル上の座標）を参考に、
// 座標はサムネイルのピクセルで書き、描画時に見開き全体に対する % に直す。
//
// 要素の種類
//   slot   : 写真の枠（撮られた順に写真が入る）。shape: "rect" | "circle"、frame: true で白フチ
//   panel  : 背景の色面
//   dots   : 点々の飾り
//   ring   : 点線の円の飾り
//   disc   : 塗りつぶしの円の飾り
//   text   : 文字
//            kind: "script"（一言。phrase: true なら album-config.js の言葉を順に使う）
//                  | "range"（そのページの日付と時間帯）| "title" | "sub" | "tile"
//
// slot には座標の順に番号が振られ、撮られた順の写真が若い番号から入る。

const C = {
  cream: "#f5f2ec",
  linen: "#ebe6dd",
  beige: "#e6e0d5",
  sand: "#dcc5ad",
  peach: "#f0d4b8",
  white: "#ffffff",
};

const R = (x0, y0, x1, y1, extra = {}) => ({ x0, y0, x1, y1, ...extra });
const circle = (cx, cy, d, extra = {}) => ({ x0: cx - d / 2, y0: cy - d / 2, x1: cx + d / 2, y1: cy + d / 2, shape: "circle", ...extra });

export const COVER = {
  name: "cover",
  bg: C.linen,
  items: [
    { type: "panel", ...R(0, 202, 628, 318), color: C.sand },
    { type: "slot", role: "first", ...R(94, 79, 224, 239) },
    { type: "text", kind: "title", x: 159, y: 258, config: "title" },
    { type: "text", kind: "sub", x: 159, y: 276, config: "subtitle" },
    { type: "text", kind: "spine", x: 314, y: 159, config: "title" },
    { type: "slot", role: "latest", ...R(337, 27, 601, 291) },
    { type: "panel", ...R(337, 236, 601, 291), color: "rgba(40,30,22,.28)" },
    { type: "text", kind: "cover-overlay", x: 469, y: 255, text: "LATEST SMILE" },
    { type: "text", kind: "range", x: 469, y: 274, range: "all" },
  ],
};

export const LAYOUTS = [
  {
    name: "grid-and-hero",
    bg: C.white,
    items: [
      { type: "slot", ...R(32, 32, 137, 101) },
      { type: "slot", ...R(143, 32, 212, 101) },
      { type: "slot", ...R(32, 107, 101, 210) },
      { type: "slot", ...R(107, 107, 212, 176) },
      { type: "slot", ...R(32, 216, 101, 285) },
      { type: "slot", ...R(107, 182, 176, 285) },
      { type: "dots", ...R(182, 188, 262, 272) },
      { type: "dots", ...R(515, 6, 612, 74) },
      { type: "text", kind: "script", x: 430, y: 48, phrase: true },
      { type: "slot", ...R(267, 67, 596, 285) },
      { type: "text", kind: "range", x: 430, y: 300 },
    ],
  },
  {
    name: "bleed-and-polaroids",
    bg: C.white,
    items: [
      { type: "slot", ...R(0, 0, 477, 318) },
      { type: "panel", ...R(477, 0, 628, 318), color: C.beige },
      { type: "slot", ...R(500, 55, 600, 154), frame: true, rot: -2 },
      { type: "slot", ...R(497, 160, 604, 266), frame: true, rot: 3 },
      { type: "text", kind: "script", x: 552, y: 30, phrase: true, small: true },
      { type: "text", kind: "range", x: 552, y: 296 },
    ],
  },
  {
    name: "tall-pair-and-grid",
    bg: C.white,
    items: [
      { type: "panel", ...R(0, 237, 628, 286), color: C.beige },
      { type: "slot", ...R(32, 32, 170, 231) },
      { type: "slot", ...R(176, 60, 313, 286) },
      { type: "text", kind: "script", x: 100, y: 262, phrase: true },
      { type: "slot", ...R(342, 32, 465, 112) },
      { type: "slot", ...R(471, 32, 596, 112) },
      { type: "slot", ...R(342, 117, 465, 197) },
      { type: "slot", ...R(471, 117, 596, 197) },
      { type: "slot", ...R(342, 202, 465, 282) },
      { type: "slot", ...R(471, 202, 596, 282) },
      { type: "text", kind: "range", x: 469, y: 300 },
    ],
  },
  {
    name: "bubbles",
    bg: C.beige,
    items: [
      { type: "disc", ...circle(247, 122, 102), color: "#f4f1eb" },
      { type: "disc", ...circle(476, 122, 45), color: "#f4f1eb" },
      { type: "disc", ...circle(220, 281, 30), color: "#f4f1eb" },
      { type: "disc", ...circle(548, 62, 30), color: "#f4f1eb" },
      { type: "ring", ...circle(247, 122, 86) },
      { type: "ring", ...circle(562, 236, 70) },
      { type: "ring", ...circle(82, 190, 50) },
      { type: "ring", ...circle(535, 68, 34) },
      { type: "text", kind: "script", x: 268, y: 40, phrase: true },
      { type: "slot", ...circle(103, 85, 135), frame: true },
      { type: "slot", ...circle(163, 205, 92), frame: true },
      { type: "slot", ...circle(265, 231, 92), frame: true },
      { type: "slot", ...circle(70, 246, 72), frame: true },
      { type: "slot", ...circle(362, 104, 92), frame: true },
      { type: "slot", ...circle(451, 63, 75), frame: true },
      { type: "slot", ...circle(548, 135, 92), frame: true },
      { type: "slot", ...circle(437, 228, 155), frame: true },
      { type: "text", kind: "range", x: 560, y: 300 },
    ],
  },
  {
    name: "half-and-framed-pair",
    bg: C.white,
    items: [
      { type: "slot", ...R(0, 0, 314, 318) },
      { type: "panel", ...R(406, 32, 597, 287), color: C.sand },
      { type: "slot", ...R(413, 39, 590, 156) },
      { type: "slot", ...R(413, 162, 590, 280) },
      { type: "text", kind: "script", x: 502, y: 17, phrase: true, small: true },
      { type: "text", kind: "range", x: 502, y: 302 },
    ],
  },
  {
    name: "band-with-tiles",
    bg: C.white,
    items: [
      { type: "panel", ...R(0, 32, 628, 286), color: C.sand },
      { type: "slot", ...R(17, 62, 111, 187), frame: true },
      { type: "slot", ...R(117, 62, 211, 157), frame: true },
      { type: "text", kind: "tile", ...R(217, 60, 311, 127), range: "page" },
      { type: "text", kind: "tile", ...R(17, 191, 111, 258), count: true },
      { type: "slot", ...R(117, 163, 211, 258), frame: true },
      { type: "slot", ...R(217, 133, 311, 258), frame: true },
      { type: "slot", ...R(317, 62, 611, 258) },
    ],
  },
  {
    name: "scatter",
    bg: C.white,
    items: [
      { type: "dots", ...R(0, 0, 628, 318), dense: true },
      { type: "slot", ...R(43, 0, 168, 84), frame: true, rot: -1 },
      { type: "slot", ...R(20, 95, 168, 304), frame: true, rot: 1 },
      { type: "slot", ...R(180, 0, 330, 148), frame: true, rot: -1.5 },
      { type: "slot", ...R(183, 210, 265, 315), frame: true, rot: 2 },
      { type: "slot", ...R(386, 78, 472, 163), frame: true, rot: -2 },
      { type: "slot", ...R(338, 176, 424, 300), frame: true, rot: 1.5 },
      { type: "slot", ...R(481, 0, 567, 90), frame: true, rot: 2 },
      { type: "slot", ...R(530, 118, 596, 220), frame: true, rot: -1 },
      { type: "slot", ...R(464, 231, 548, 315), frame: true, rot: 1 },
      { type: "text", kind: "script", x: 284, y: 176, phrase: true, small: true },
      { type: "text", kind: "range", x: 284, y: 192 },
    ],
  },
  {
    name: "pair-and-quad",
    bg: C.white,
    items: [
      { type: "panel", ...R(0, 105, 628, 318), color: C.linen },
      { type: "slot", ...R(32, 32, 203, 286) },
      { type: "slot", ...R(207, 32, 377, 286) },
      { type: "text", kind: "script", x: 500, y: 62, phrase: true },
      { type: "dots", ...R(510, 6, 612, 84) },
      { type: "slot", ...R(403, 94, 499, 189) },
      { type: "slot", ...R(503, 94, 598, 189) },
      { type: "slot", ...R(403, 193, 499, 287) },
      { type: "slot", ...R(503, 193, 598, 287) },
      { type: "text", kind: "range", x: 500, y: 304 },
    ],
  },
  {
    name: "panel-trio-and-hero",
    bg: C.white,
    items: [
      { type: "panel", ...R(0, 0, 520, 318), color: C.peach },
      { type: "ring", ...circle(175, 45, 62) },
      { type: "ring", ...circle(72, 238, 84) },
      { type: "ring", ...circle(286, 162, 40) },
      { type: "ring", ...circle(36, 280, 40) },
      { type: "slot", ...R(17, 65, 179, 187), frame: true },
      { type: "slot", ...R(191, 43, 301, 153), frame: true },
      { type: "slot", ...R(127, 166, 273, 273), frame: true },
      { type: "slot", ...R(326, 17, 613, 301) },
      { type: "text", kind: "script", x: 236, y: 24, phrase: true },
      { type: "text", kind: "range", x: 160, y: 300 },
    ],
  },
];
