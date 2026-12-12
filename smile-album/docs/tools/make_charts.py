"""README のグラフを作るスクリプト。

  python make_charts.py <比較データの CSV> <出力フォルダ> <日本語フォントの TTF>

比較データは smile_album.compare で記録したもの（docs/data/smile_compare_20261212.csv）。
Raspberry Pi 5 の数値は smile_album.bench で計測した結果。
"""
import sys
import numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm

CSV, OUT, FONT = sys.argv[1], sys.argv[2], sys.argv[3]
fm.fontManager.addfont(FONT)
plt.rcParams.update({
    "font.family": fm.FontProperties(fname=FONT).get_name(), "font.size": 11, "axes.edgecolor": "#c9c9c9",
    "axes.labelcolor": "#4a4a4a", "xtick.color": "#6b6b6b", "ytick.color": "#6b6b6b",
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
    "grid.color": "#ececec", "grid.linewidth": 0.8, "axes.axisbelow": True,
    "figure.facecolor": "white", "axes.facecolor": "white", "savefig.dpi": 200,
})
INK, INK2 = "#2b2b2b", "#6b6b6b"
BLUE, ORANGE = "#257de0", "#f47230"

df = pd.read_csv(CSV)
df["t"] = df.time - df.time.min()
df["quality"] = df.eyeSquint + df.fer_happy + 2 * np.minimum(df.jawOpen, 0.15)

def auc(p, n):
    p, n = np.asarray(p), np.asarray(n)
    return (p[:, None] > n[None, :]).mean() + 0.5 * (p[:, None] == n[None, :]).mean()

s = df[(df.mouthSmile >= 0.5) & df.tag.isin(["natural", "fake"])]
nat, fake = s[s.tag == "natural"], s[s.tag == "fake"]

# ---------- 1. 口角だけ vs 今の笑顔の質：分布 ----------
fig, axes = plt.subplots(1, 2, figsize=(10, 3.9))
for ax, col, title, bins in [
    (axes[0], "mouthSmile", "口角の値だけで比べた場合（最初の方式）", np.linspace(0.5, 1.0, 26)),
    (axes[1], "quality", "笑顔の質で比べた場合（今の方式）", np.linspace(0.6, 2.4, 31)),
]:
    a = auc(nat[col], fake[col])
    for d, c, lab in [(fake, ORANGE, "作り笑い"), (nat, BLUE, "自然な笑顔")]:
        ax.hist(d[col], bins=bins, color=c, alpha=0.55, edgecolor="white", linewidth=1, label=lab,
                weights=np.ones(len(d)) / len(d) * 100)
    ax.set_title(title, fontsize=12, color=INK, loc="left", pad=10)
    ax.text(0.03 if col == "mouthSmile" else 0.97, 0.95, f"見分けられる確率 {a:.2f}", transform=ax.transAxes,
            ha="left" if col == "mouthSmile" else "right", va="top",
            fontsize=12.5, color=INK, fontweight="bold")
    ax.set_ylabel("フレームの割合（%）")
    ax.grid(axis="x", visible=False)
axes[0].set_xlabel("口角の値（mouthSmile）")
axes[1].set_xlabel("目の細まり ＋ 喜びの確率 ＋ 口の開き")
axes[1].legend(frameon=False, loc="upper left", fontsize=10.5)
fig.text(0.01, 0.005, f"笑顔と判定された（口角 0.5 以上の）フレーム。自然な笑顔 {len(nat)} 枚、作り笑い {len(fake)} 枚。",
         fontsize=9, color=INK2)
fig.tight_layout(rect=(0, 0.04, 1, 1))
fig.savefig(f"{OUT}/chart_separation.png"); plt.close(fig)

# ---------- 2. 値ごとの見分けやすさ ----------
items = [("口角（mouthSmile）", "mouthSmile"), ("喜びの確率（表情認識）", "fer_happy"),
         ("目の細まり（eyeSquint）", "eyeSquint"), ("口の開き（jawOpen）", "jawOpen"),
         ("今の組み合わせ（笑顔の質）", "quality")]
vals = [auc(nat[c], fake[c]) for _, c in items]
fig, ax = plt.subplots(figsize=(8.4, 3.4))
y = np.arange(len(items))[::-1]
colors = [BLUE] * (len(items) - 1) + ["#1757ac"]
ax.barh(y, vals, color=colors, height=0.56)
for yi, v, (lab, _) in zip(y, vals, items):
    ax.text(v + 0.006, yi, f"{v:.2f}", va="center", fontsize=11, color=INK,
            fontweight="bold" if lab.startswith("今") else "normal")
ax.set_yticks(y, [lab for lab, _ in items])
ax.set_xlim(0.5, 1.0)
ax.axvline(0.5, color="#c9c9c9", linewidth=1)
ax.set_xlabel("自然な笑顔と作り笑いを見分けられる確率（0.5 = 見分けられない、1.0 = 完全に見分けられる）")
ax.grid(axis="y", visible=False)
ax.set_title("どの値なら自然な笑顔を見分けられるか", fontsize=12, color=INK, loc="left", pad=10)
fig.tight_layout()
fig.savefig(f"{OUT}/chart_features.png"); plt.close(fig)

# ---------- 3. 時間ごとの判定と、選ばれた瞬間 ----------
seq = df[df.tag.isin(["natural", "fake"])].sort_values("t")
fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 5.2), sharex=True, gridspec_kw={"height_ratios": [1, 1.25]})
for ax in (ax1, ax2):
    ax.axvspan(0, 8.0, color="#eef5fd", zorder=0)
    ax.axvspan(8.0, seq.t.max(), color="#fef1ea", zorder=0)
ax1.text(4.0, 1.04, "自然な笑顔", ha="center", va="bottom", fontsize=10.5, color=INK2, transform=ax1.get_xaxis_transform())
ax1.text((8 + seq.t.max()) / 2, 1.04, "作り笑い", ha="center", va="bottom", fontsize=10.5, color=INK2, transform=ax1.get_xaxis_transform())
ax1.plot(seq.t, seq.mouthSmile, color=INK2, linewidth=1.6)
ax1.axhline(0.5, color="#9c9c9c", linestyle=(0, (4, 3)), linewidth=1.2)
ax1.text(1.2, 0.46, "この線より上を笑顔とみなす（0.5）", ha="left", va="top", fontsize=9.5, color=INK2)
ax1.set_ylabel("口角の値")
ax1.set_ylim(0, 1.05)
ax1.grid(axis="x", visible=False)

blink_pen = np.where(seq.blink >= 0.6, 0.3, 0)
score = np.where(seq.mouthSmile >= 0.5, 3 + seq.quality - blink_pen, np.nan)
ax2.plot(seq.t, score, color=BLUE, linewidth=2)
i = int(np.nanargmax(score))
ax2.scatter([seq.t.iloc[i]], [score[i]], s=90, color="#1757ac", zorder=5, edgecolor="white", linewidth=2)
ax2.annotate(f"選ばれた瞬間（{score[i]:.2f} 点）", (seq.t.iloc[i], score[i]), xytext=(seq.t.iloc[i] + 1.2, 5.35),
             fontsize=10.5, color=INK, va="center", arrowprops=dict(arrowstyle="-", color="#9c9c9c", lw=1))
ax2.set_ylabel("点数（1人のとき）")
ax2.set_xlabel("経過時間（秒）")
ax2.set_ylim(3.0, 5.6)
ax2.grid(axis="x", visible=False)
ax2.text(0.0, -0.36, "線が途切れているところは、口角が 0.5 未満で笑顔とみなさなかったフレーム。点数 = 笑顔の人数 × 3 ＋ 笑顔の質 − 減点。",
         transform=ax2.transAxes, fontsize=9, color=INK2)
fig.suptitle("1フレームごとの判定と、その中から選ばれる1枚", x=0.01, ha="left", fontsize=12, color=INK)
fig.tight_layout(rect=(0, 0.02, 1, 0.97))
fig.savefig(f"{OUT}/chart_timeline.png"); plt.close(fig)

# ---------- 4. Raspberry Pi 5 での処理 ----------
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 3.2), gridspec_kw={"width_ratios": [1.15, 1]})
stages = [("顔と表情の判定（MediaPipe）", 25.6, 31.9), ("画像の縮小", 0.6, 0.6)]
yy = np.arange(len(stages))[::-1]
ax1.barh(yy, [m for _, m, _ in stages], color=BLUE, height=0.5)
for yi, (lab, m, p95) in zip(yy, stages):
    ax1.text(m + 0.6, yi, f"平均 {m:.1f}ms", va="center", fontsize=10.5, color=INK)
ax1.set_yticks(yy, [lab for lab, _, _ in stages])
ax1.set_xlim(0, 36)
ax1.set_xlabel("1フレームあたりの処理時間（ミリ秒）")
ax1.grid(axis="y", visible=False)
ax1.set_title("1フレームの判定にかかる時間", fontsize=12, color=INK, loc="left", pad=10)

cap = [("処理できる最大の回数", 38.2), ("実際に判定している回数", 10.0)]
yy = np.arange(len(cap))[::-1]
ax2.barh(yy, [v for _, v in cap], color=[BLUE, "#84b9f3"], height=0.5)
for yi, (lab, v) in zip(yy, cap):
    ax2.text(v + 0.6, yi, f"{v:.0f} 回/秒" if v == 10 else f"{v:.1f} 回/秒", va="center", fontsize=10.5, color=INK)
ax2.set_yticks(yy, [lab for lab, _ in cap])
ax2.set_xlim(0, 46)
ax2.set_xlabel("1秒あたりの判定回数")
ax2.grid(axis="y", visible=False)
ax2.set_title("顔が写っているときの判定の余裕", fontsize=12, color=INK, loc="left", pad=10)
fig.text(0.01, 0.01, "Raspberry Pi 5 で20秒間計測（判定用の画像 640×360、1人が写った状態）。顔と表情の判定は遅いときでも 31.9ms、計測中の CPU 温度は 57〜62℃。",
         fontsize=9, color=INK2)
fig.tight_layout(rect=(0, 0.06, 1, 1))
fig.savefig(f"{OUT}/chart_pi.png"); plt.close(fig)
print("max score at t=%.1fs tag=%s" % (seq.t.iloc[i], seq.tag.iloc[i]))
