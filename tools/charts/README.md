# tools/charts

アピールシート（ルートの README.md）に載せているグラフを作る Rust のプログラムです。笑顔の比較データ `docs/data/smile_compare_20261212.csv` を読んで、`docs/images/chart_*.png` の4枚を書き出します。Raspberry Pi 5 の処理時間は、`python -m smile_album.tools.bench` で測った値を書き込んでいます。

```bash
cd tools/charts
cargo run --release -- ../../docs/data/smile_compare_20261212.csv ../../docs/images <日本語フォントの TTF>
```

README の画像は IPAex ゴシック（ipaexg.ttf）で作っています。同じデータとフォントからは、何度作っても同じ画像になります。
