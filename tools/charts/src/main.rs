//! README のグラフを作るプログラム。
//!
//!   cd tools/charts
//!   cargo run --release -- ../../docs/data/smile_compare_20261212.csv ../../docs/images <日本語フォントの TTF>
//!
//! README の画像は IPAex ゴシック（ipaexg.ttf）で作っている。
//!
//! 比較データは smile_album.compare で記録したもの（docs/data/smile_compare_20261212.csv）。
//! Raspberry Pi 5 の数値は smile_album.bench で計測した結果。

use plotters::coord::Shift;
use plotters::prelude::*;
use plotters::style::text_anchor::{HPos, Pos, VPos};
use plotters::style::{register_font, FontStyle};
use std::error::Error;

type R<T> = Result<T, Box<dyn Error>>;
type Area<'a> = DrawingArea<SVGBackend<'a>, Shift>;

const INK: RGBColor = RGBColor(0x19, 0x19, 0x19);
const INK2: RGBColor = RGBColor(0x66, 0x66, 0x66);
const AXIS: RGBColor = RGBColor(0xc9, 0xc9, 0xc9);
const GRID: RGBColor = RGBColor(0xec, 0xec, 0xec);
const BLUE: RGBColor = RGBColor(0x25, 0x7d, 0xe0);
const BLUE_DARK: RGBColor = RGBColor(0x17, 0x57, 0xac);
const BLUE_LIGHT: RGBColor = RGBColor(0xa9, 0xcd, 0xf5);
const ORANGE: RGBColor = RGBColor(0xf4, 0x72, 0x30);
const BAND_BLUE: RGBColor = RGBColor(0xee, 0xf5, 0xfd);
const BAND_ORANGE: RGBColor = RGBColor(0xfe, 0xf1, 0xea);

const W: u32 = 2000;

fn font(size: u32, color: RGBColor) -> TextStyle<'static> {
    TextStyle { font: ("sans-serif", size).into_font(), color: color.to_backend_color(), pos: Pos::new(HPos::Left, VPos::Top) }
}
fn at(style: TextStyle<'static>, h: HPos, v: VPos) -> TextStyle<'static> {
    style.pos(Pos::new(h, v))
}

struct Row {
    t: f64,
    tag: String,
    smile: f64,
    eye: f64,
    jaw: f64,
    blink: f64,
    happy: f64,
}
impl Row {
    fn quality(&self) -> f64 {
        self.eye + self.happy + 2.0 * self.jaw.min(0.15)
    }
}

fn load(path: &str) -> R<Vec<Row>> {
    let text = std::fs::read_to_string(path)?;
    let mut lines = text.lines();
    let head: Vec<&str> = lines.next().ok_or("空の CSV")?.split(',').collect();
    let col = |n: &str| head.iter().position(|h| *h == n).ok_or(format!("列 {n} がありません"));
    let (ct, ctag, cs, ce, cj, cb, ch) =
        (col("time")?, col("tag")?, col("mouthSmile")?, col("eyeSquint")?, col("jawOpen")?, col("blink")?, col("fer_happy")?);
    let mut rows = Vec::new();
    for l in lines.filter(|l| !l.trim().is_empty()) {
        let f: Vec<&str> = l.split(',').collect();
        rows.push(Row {
            t: f[ct].parse()?,
            tag: f[ctag].to_string(),
            smile: f[cs].parse()?,
            eye: f[ce].parse()?,
            jaw: f[cj].parse()?,
            blink: f[cb].parse()?,
            happy: f[ch].parse()?,
        });
    }
    let t0 = rows.iter().map(|r| r.t).fold(f64::INFINITY, f64::min);
    rows.iter_mut().for_each(|r| r.t -= t0);
    Ok(rows)
}

/// 自然な笑顔から1枚、作り笑いから1枚を選んだとき、自然な笑顔の値のほうが大きくなる確率。
fn auc(p: &[f64], n: &[f64]) -> f64 {
    let mut s = 0.0;
    for a in p {
        for b in n {
            s += if a > b { 1.0 } else if a == b { 0.5 } else { 0.0 };
        }
    }
    s / (p.len() * n.len()) as f64
}

/// 図の上の見出しと説明。残りの領域を返す。
fn header<'a>(root: &Area<'a>, title: &str, lead: &str) -> R<Area<'a>> {
    root.fill(&WHITE)?;
    root.draw_text(title, &font(48, INK), (56, 40))?;
    let mut y = 112;
    for line in lead.lines() {
        root.draw_text(line, &font(30, INK2), (56, y))?;
        y += 44;
    }
    Ok(root.margin(y as u32 + 30, 0, 0, 0))
}

fn footer(root: &Area, note: &str) -> R<()> {
    let (_, h) = root.dim_in_pixel();
    root.draw_text(note, &at(font(26, INK2), HPos::Left, VPos::Bottom), (56, h as i32 - 28))?;
    Ok(())
}

// ---------- 1. 1フレームごとの判定と、選ばれる1枚 ----------
fn timeline(rows: &[Row], out: &str) -> R<()> {
    let seq: Vec<&Row> = {
        let mut v: Vec<&Row> = rows.iter().filter(|r| r.tag == "natural" || r.tag == "fake").collect();
        v.sort_by(|a, b| a.t.partial_cmp(&b.t).unwrap());
        v
    };
    let tmax = seq.last().unwrap().t;
    let split = seq.iter().find(|r| r.tag == "fake").unwrap().t;
    let score: Vec<Option<f64>> = seq
        .iter()
        .map(|r| (r.smile >= 0.5).then(|| 3.0 + r.quality() - if r.blink >= 0.6 { 0.3 } else { 0.0 }))
        .collect();
    let (best_i, best) = score
        .iter()
        .enumerate()
        .filter_map(|(i, s)| s.map(|s| (i, s)))
        .fold((0, f64::MIN), |a, b| if b.1 > a.1 { b } else { a });

    let path = format!("{out}/chart_timeline.svg");
    let root = SVGBackend::new(&path, (W, 1220)).into_drawing_area();
    let body = header(
        &root,
        "1フレームごとの判定と、その中から選ばれる1枚",
        "自然な笑顔を8秒ほど続けてから、作り笑いに切り替えたときの記録。\n口角が 0.5 を超えている間だけ点数を付けて、一番高いフレームをアルバムに残す。",
    )?;
    let body = body.margin(0, 20, 30, 30);
    let (top, bottom) = body.split_vertically(480);
    let bottom = bottom.margin(40, 0, 0, 0);

    let panel_title = |a: &Area, s: &str| a.draw_text(s, &font(32, INK), (26, 0));
    let bands = |c: &mut ChartContext<SVGBackend, Cartesian2d<plotters::coord::types::RangedCoordf64, plotters::coord::types::RangedCoordf64>>, y0: f64, y1: f64| -> R<()> {
        c.draw_series([
            Rectangle::new([(0.0, y0), (split, y1)], BAND_BLUE.filled()),
            Rectangle::new([(split, y0), (tmax, y1)], BAND_ORANGE.filled()),
        ])?;
        Ok(())
    };

    // 上：口角の値
    panel_title(&top, "笑顔かどうかの判定：口角の値（mouthSmile、0〜1）")?;
    let mut c = ChartBuilder::on(&top.margin(50, 0, 0, 0))
        .y_label_area_size(90)
        .x_label_area_size(20)
        .build_cartesian_2d(0.0..tmax.ceil(), 0.0..1.05)?;
    bands(&mut c, 0.0, 1.05)?;
    c.configure_mesh()
        .disable_x_mesh()
        .light_line_style(TRANSPARENT)
        .bold_line_style(GRID.stroke_width(2))
        .axis_style(AXIS.stroke_width(2))
        .y_labels(3)
        .x_labels(0)
        .y_label_formatter(&|v| format!("{v:.1}"))
        .label_style(font(28, INK2))
        .draw()?;
    let ymid = c.backend_coord(&(0.0, 1.0)).1;
    let lx = |x: f64| c.backend_coord(&(x, 0.0)).0;
    top.draw_text("自然な笑顔", &at(font(30, BLUE_DARK), HPos::Center, VPos::Bottom), (lx(split / 2.0) - top.get_base_pixel().0, ymid - top.get_base_pixel().1 - 4))?;
    top.draw_text("作り笑い", &at(font(30, ORANGE), HPos::Center, VPos::Bottom), (lx((split + tmax) / 2.0) - top.get_base_pixel().0, ymid - top.get_base_pixel().1 - 4))?;
    c.draw_series(LineSeries::new([(0.0, 0.5), (tmax, 0.5)], ShapeStyle::from(&RGBColor(0x9c, 0x9c, 0x9c)).stroke_width(2)))?;
    c.draw_series(LineSeries::new(seq.iter().map(|r| (r.t, r.smile)), INK2.stroke_width(4)))?;
    c.draw_series([Text::new("ここより上を笑顔として扱う", (2.6, 0.47), at(font(28, INK2), HPos::Left, VPos::Top))])?;

    // 下：点数
    panel_title(&bottom, "選ぶための点数（1人のとき = 3 ＋ 笑顔の質 − 減点）")?;
    let mut c = ChartBuilder::on(&bottom.margin(50, 0, 0, 0))
        .y_label_area_size(90)
        .x_label_area_size(80)
        .build_cartesian_2d(0.0..tmax.ceil(), 4.0..5.2)?;
    bands(&mut c, 4.0, 5.2)?;
    c.configure_mesh()
        .disable_x_mesh()
        .light_line_style(TRANSPARENT)
        .bold_line_style(GRID.stroke_width(2))
        .axis_style(AXIS.stroke_width(2))
        .y_labels(4)
        .x_labels(11)
        .x_label_formatter(&|v| format!("{v:.0}秒"))
        .y_label_formatter(&|v| format!("{v:.1}"))
        .label_style(font(28, INK2))
        .draw()?;
    // 口角が 0.5 未満のところで線を切る
    let mut seg: Vec<(f64, f64)> = Vec::new();
    for (r, s) in seq.iter().zip(&score) {
        match s {
            Some(v) => seg.push((r.t, v.clamp(4.0, 5.2))),
            None if !seg.is_empty() => {
                c.draw_series(LineSeries::new(seg.drain(..), BLUE.stroke_width(4)))?;
            }
            None => {}
        }
    }
    if !seg.is_empty() {
        c.draw_series(LineSeries::new(seg, BLUE.stroke_width(4)))?;
    }
    let bt = seq[best_i].t;
    c.draw_series([Circle::new((bt, best), 13, WHITE.filled()), Circle::new((bt, best), 9, BLUE_DARK.filled())])?;
    c.draw_series([Text::new(format!("選ばれた瞬間（{best:.2} 点）"), (bt + 0.35, best + 0.02), at(font(30, INK), HPos::Left, VPos::Bottom))])?;
    let gap = seq.iter().zip(&score).skip_while(|(_, s)| s.is_some()).skip_while(|(_, s)| s.is_none()).find(|(_, s)| s.is_none());
    if let Some((r, _)) = gap {
        c.draw_series([Text::new("線が切れている所は笑顔として扱っていない", (r.t - 0.3, 4.12), at(font(26, INK2), HPos::Center, VPos::Top))])?;
    }
    root.present()?;
    Ok(())
}

// ---------- 2. 口角の値と笑顔の質での分布の違い ----------
fn separation(nat: &[&Row], fake: &[&Row], out: &str) -> R<()> {
    let path = format!("{out}/chart_separation.svg");
    let root = SVGBackend::new(&path, (W, 1220)).into_drawing_area();
    let body = header(
        &root,
        "自然な笑顔と作り笑いは、どの値なら分かれるか",
        &format!("笑顔として扱ったフレームを、自然な笑顔 {} 枚は上向き、作り笑い {} 枚は下向きに並べた。\n上下の山がずれているほど、その値で見分けやすい。", nat.len(), fake.len()),
    )?;
    footer(&root, "見分けられる確率は、自然な笑顔と作り笑いを1枚ずつ並べたとき、自然な笑顔のほうに高い値が付く割合。")?;
    let body = body.margin(0, 90, 20, 20);
    let (l, r) = body.split_horizontally(990);

    type F = fn(&Row) -> f64;
    let panels: [(&Area, &str, &str, &str, F, f64, f64, usize); 2] = [
        (&l, "最初の方式：口角の値だけ", "上下の山が同じあたりにある。作り笑いでも高い値が出てしまう", "口角の値（mouthSmile）", |r| r.smile, 0.5, 1.0, 20),
        (&r, "今の方式：笑顔の質", "上下の山が左右に分かれた。自然な笑顔のほうが高い値になる", "笑顔の質（目の細まり ＋ 喜びの確率 ＋ 口の開き）", |r| r.quality(), 1.3, 2.0, 21),
    ];
    for (area, title, takeaway, xdesc, f, lo, hi, bins) in panels {
        let pn: Vec<f64> = nat.iter().map(|r| f(r)).collect();
        let pf: Vec<f64> = fake.iter().map(|r| f(r)).collect();
        let a = auc(&pn, &pf);
        area.draw_text(title, &font(34, INK), (26, 0))?;
        area.draw_text(&format!("見分けられる確率 {a:.2}（100回中{:.0}回）", a * 100.0), &at(font(38, BLUE_DARK), HPos::Left, VPos::Top), (26, 50))?;
        area.draw_text(takeaway, &at(font(28, INK), HPos::Left, VPos::Top), (26, 104))?;
        let w = (hi - lo) / bins as f64;
        let hist = |v: &[f64]| {
            let mut h = vec![0.0; bins];
            for x in v {
                let i = (((x - lo) / w).floor() as isize).clamp(0, bins as isize - 1) as usize;
                h[i] += 100.0 / v.len() as f64;
            }
            h
        };
        let (hn, hf) = (hist(&pn), hist(&pf));
        let ymax = hn.iter().chain(&hf).cloned().fold(0.0, f64::max);
        let ymax = (ymax / 10.0).ceil() * 10.0;
        let mut c = ChartBuilder::on(&area.margin(170, 0, 0, 0))
            .y_label_area_size(90)
            .x_label_area_size(90)
            .build_cartesian_2d(lo..hi, -ymax..ymax)?;
        c.configure_mesh()
            .disable_x_mesh()
            .light_line_style(TRANSPARENT)
            .bold_line_style(GRID.stroke_width(2))
            .axis_style(AXIS.stroke_width(2))
            .y_labels(5)
            .x_labels(6)
            .y_label_formatter(&|v| format!("{:.0}%", v.abs()))
            .x_label_formatter(&|v| format!("{v:.1}"))
            .x_desc(xdesc)
            .label_style(font(28, INK2))
            .axis_desc_style(font(28, INK2))
            .draw()?;
        let gap = w * 0.06;
        c.draw_series(hn.iter().enumerate().filter(|(_, v)| **v > 0.0).map(|(i, v)| {
            let x0 = lo + i as f64 * w;
            Rectangle::new([(x0 + gap, 0.0), (x0 + w - gap, *v)], BLUE.filled())
        }))?;
        c.draw_series(hf.iter().enumerate().filter(|(_, v)| **v > 0.0).map(|(i, v)| {
            let x0 = lo + i as f64 * w;
            Rectangle::new([(x0 + gap, -*v), (x0 + w - gap, 0.0)], ORANGE.filled())
        }))?;
        c.draw_series(LineSeries::new([(lo, 0.0), (hi, 0.0)], INK2.stroke_width(2)))?;
        c.draw_series([
            Text::new("自然な笑顔", (lo + w * 0.4, ymax * 0.9), at(font(30, BLUE_DARK), HPos::Left, VPos::Center)),
            Text::new("作り笑い", (lo + w * 0.4, -ymax * 0.9), at(font(30, ORANGE), HPos::Left, VPos::Center)),
        ])?;
    }
    root.present()?;
    Ok(())
}

/// 横棒グラフ（項目名を左に書く）。
fn hbars(area: &Area, items: &[(&str, f64, RGBColor, String)], x: std::ops::Range<f64>, label_w: u32, xfmt: &dyn Fn(&f64) -> String, xlabels: usize) -> R<()> {
    let n = items.len() as f64;
    let mut c = ChartBuilder::on(area)
        .y_label_area_size(label_w)
        .x_label_area_size(60)
        .build_cartesian_2d(x.clone(), 0.0..n)?;
    c.configure_mesh()
        .disable_y_mesh()
        .light_line_style(TRANSPARENT)
        .bold_line_style(GRID.stroke_width(2))
        .axis_style(AXIS.stroke_width(2))
        .y_labels(0)
        .x_labels(xlabels)
        .x_label_formatter(xfmt)
        .label_style(font(28, INK2))
        .draw()?;
    let span = x.end - x.start;
    for (i, (name, v, color, text)) in items.iter().enumerate() {
        let yc = n - i as f64 - 0.5;
        c.draw_series([Rectangle::new([(x.start, yc - 0.28), (*v, yc + 0.28)], color.filled())])?;
        c.draw_series([Text::new(text.clone(), (*v + span * 0.012, yc), at(font(30, INK), HPos::Left, VPos::Center))])?;
        let (px, py) = c.backend_coord(&(x.start, yc));
        let base = area.get_base_pixel();
        area.draw_text(name, &at(font(30, INK), HPos::Right, VPos::Center), (px - base.0 - 20, py - base.1))?;
    }
    Ok(())
}

// ---------- 3. 値ごとの見分けやすさ ----------
fn features(nat: &[&Row], fake: &[&Row], out: &str) -> R<()> {
    type F = fn(&Row) -> f64;
    let list: [(&str, F); 5] = [
        ("口角（mouthSmile）", |r| r.smile),
        ("喜びの確率（表情認識）", |r| r.happy),
        ("目の細まり（eyeSquint）", |r| r.eye),
        ("口の開き（jawOpen）", |r| r.jaw),
        ("今の組み合わせ（笑顔の質）", |r| r.quality()),
    ];
    let items: Vec<(&str, f64, RGBColor, String)> = list
        .iter()
        .enumerate()
        .map(|(i, (name, f))| {
            let v = auc(&nat.iter().map(|r| f(r)).collect::<Vec<_>>(), &fake.iter().map(|r| f(r)).collect::<Vec<_>>());
            let last = i == list.len() - 1;
            (*name, v, if last { BLUE_DARK } else { BLUE_LIGHT }, format!("{v:.2}"))
        })
        .collect();
    let path = format!("{out}/chart_features.svg");
    let root = SVGBackend::new(&path, (W, 980)).into_drawing_area();
    let body = header(
        &root,
        "1つの値より、組み合わせたほうが見分けやすい",
        "同じフレームで、値を1つずつ使った場合と、今の組み合わせを比べた。\n0.5 だと当てずっぽうと変わらず、1.0 なら完全に見分けられる。",
    )?;
    footer(&root, "最初は口角だけで点数を付けていた。今は口角で笑顔かどうかを決めて、残りの3つを足した値で選んでいる。")?;
    hbars(&body.margin(10, 120, 40, 40), &items, 0.5..1.0, 540, &|v| format!("{v:.1}"), 6)?;
    root.present()?;
    Ok(())
}

// ---------- 4. Raspberry Pi 5 での処理時間 ----------
fn pi(out: &str) -> R<()> {
    let path = format!("{out}/chart_pi.svg");
    let root = SVGBackend::new(&path, (W, 900)).into_drawing_area();
    let body = header(
        &root,
        "Raspberry Pi 5 でも処理には余裕がある",
        "eMeet の Web カメラをつなぎ、1人が写った状態で20秒間測った。\n判定には 640×360 に縮小した画像を使っている。",
    )?;
    footer(&root, "顔と表情の判定は遅いときでも 31.9ms。測っている間の CPU 温度は 57〜62℃だった。")?;
    let body = body.margin(0, 110, 20, 20);
    let (l, r) = body.split_horizontally(1000);
    l.draw_text("1フレームの判定にかかる時間（ミリ秒）", &font(32, INK), (26, 0))?;
    hbars(
        &l.margin(70, 0, 0, 0),
        &[
            ("顔と表情の判定", 25.6, BLUE, "平均 25.6ms".into()),
            ("画像の縮小", 0.6, BLUE, "平均 0.6ms".into()),
        ],
        0.0..40.0,
        290,
        &|v| format!("{v:.0}"),
        5,
    )?;
    r.draw_text("1秒あたりの判定回数（顔が写っているとき）", &font(32, INK), (26, 0))?;
    hbars(
        &r.margin(70, 0, 0, 0),
        &[
            ("処理できる最大", 38.2, BLUE_LIGHT, "38.2 回".into()),
            ("実際の判定", 10.0, BLUE, "10 回".into()),
        ],
        0.0..50.0,
        290,
        &|v| format!("{v:.0}"),
        6,
    )?;
    root.present()?;
    Ok(())
}

fn main() -> R<()> {
    let a: Vec<String> = std::env::args().collect();
    if a.len() != 4 {
        return Err("使い方: smile-charts <比較データの CSV> <出力フォルダ> <日本語フォントの TTF>".into());
    }
    let bytes: &'static [u8] = Box::leak(std::fs::read(&a[3])?.into_boxed_slice());
    register_font("sans-serif", FontStyle::Normal, bytes).map_err(|_| "フォントを読めませんでした")?;
    std::fs::create_dir_all(&a[2])?;
    let rows = load(&a[1])?;
    let smiling: Vec<&Row> = rows.iter().filter(|r| r.smile >= 0.5).collect();
    let nat: Vec<&Row> = smiling.iter().copied().filter(|r| r.tag == "natural").collect();
    let fake: Vec<&Row> = smiling.iter().copied().filter(|r| r.tag == "fake").collect();
    timeline(&rows, &a[2])?;
    separation(&nat, &fake, &a[2])?;
    features(&nat, &fake, &a[2])?;
    pi(&a[2])?;
    // SVG を PNG にする（文字の組みと線のなめらかさを整えるため resvg で描く）
    let mut opt = resvg::usvg::Options::default();
    opt.fontdb_mut().load_font_data(bytes.to_vec());
    let family = opt.fontdb.faces().next().and_then(|f| f.families.first().map(|(n, _)| n.clone())).ok_or("フォント名を読めませんでした")?;
    opt.fontdb_mut().set_sans_serif_family(family);
    for name in ["chart_timeline", "chart_separation", "chart_features", "chart_pi"] {
        let svg_path = format!("{}/{name}.svg", a[2]);
        let tree = resvg::usvg::Tree::from_str(&std::fs::read_to_string(&svg_path)?, &opt)?;
        let size = tree.size().to_int_size();
        let mut pix = resvg::tiny_skia::Pixmap::new(size.width(), size.height()).ok_or("画像を作れませんでした")?;
        resvg::render(&tree, resvg::tiny_skia::Transform::identity(), &mut pix.as_mut());
        pix.save_png(format!("{}/{name}.png", a[2]))?;
        std::fs::remove_file(svg_path)?;
    }
    Ok(())
}
