# みんなの銀行（kakeibo-inflation-app）

物価上昇に適応した貯金管理ができる家計分析Webアプリ。授業「社会情報プロジェクト実習II」のグループ課題です。

- 対象：貯金管理をしたい人（主な想定は若者・学生。どの年代でも使えるようにする）
- 最終目標：Streamlit でWebアプリにし、Streamlit Community Cloud で公開する
- **現在の段階：データ分析の部分（Jupyterノートブック）を作成中**

> ⚠️ 将来の数字は予測ではなく、前提を置いた試算です。投資の結果は保証されず、投資の助言でもありません。

## 分析と担当

| # | 分析 | 担当 | ノートブック |
|---|---|---|---|
| 1 | お金の使い方の分析（月ごとの収支、費目別の割合） | 堀江 | 第4回に作成 |
| 2 | 将来の生活費の予測（e-StatのCPIから上昇率→5年後・10年後の生活費） | 堀江・佐伯 | 第4回に作成 |
| 3 | 貯金・投資のシミュレーション（毎月積立の複利計算、yfinance） | 相川 | `notebooks/02_savings_investment_simulation.ipynb` |
| - | 架空の家計簿CSV（サンプルデータ） | 相川 | `notebooks/01_make_sample_kakeibo.ipynb` |

ノートブックはメンバーごとに分けます（同じ `.ipynb` を複数人で編集すると git で衝突しやすいため）。

## フォルダ構成

```
.
├── CLAUDE.md              # プロジェクトの前提とルール
├── README.md
├── requirements.txt
├── data/
│   ├── sample_kakeibo_student.csv   # 架空の家計簿（大学生）※チームのメイン
│   ├── sample_kakeibo_worker.csv    # 架空の家計簿（20代社会人）
│   └── cache/                       # yfinanceで取得したデータ（gitに入れない）
├── notebooks/
│   ├── 01_make_sample_kakeibo.ipynb
│   └── 02_savings_investment_simulation.ipynb
├── outputs/               # グラフのPNG
└── docs/                  # 作業メモ
```

## セットアップ（Windows）

Python 3.12 以降を使います。

```powershell
# 1. リポジトリを取得してフォルダに入る
git clone https://github.com/<アカウント名>/kakeibo-inflation-app.git
cd kakeibo-inflation-app

# 2. 仮想環境を作って有効にする
py -3.12 -m venv .venv
.venv\Scripts\activate

# 3. ライブラリを入れる
python -m pip install --upgrade pip
pip install -r requirements.txt
```

macOS の場合は `python3 -m venv .venv` → `source .venv/bin/activate` です。

> グラフの日本語表示には `matplotlib-fontja`（`import matplotlib_fontja`）を使います。`japanize-matplotlib` は Python 3.12 以降でエラーになるので使いません。

## 実行方法

### VS Code で開く場合
1. VS Code でこのフォルダを開き、`notebooks/` の `.ipynb` を開く
2. 右上の「カーネルの選択」→「Python 環境」→ **`.venv`（`.venv\Scripts\python.exe`）** を選ぶ
3. 「すべて実行」

### コマンドで上から全部実行する場合
```powershell
cd notebooks
..\.venv\Scripts\python.exe -m nbconvert --to notebook --execute --inplace 01_make_sample_kakeibo.ipynb
..\.venv\Scripts\python.exe -m nbconvert --to notebook --execute --inplace 02_savings_investment_simulation.ipynb
```

> `jupyter nbconvert` と書くと、PCに入っている別の Python の jupyter が呼ばれて「No such kernel named python3」になることがあります。上のように `.venv` の python から `-m nbconvert` で呼ぶと確実です。

- `02` を初めて実行すると、yfinance で株価・為替を取得して `data/cache/` に保存します（2回目以降はそれを読み込む）。最新のデータに取り直したいときは `data/cache/` のCSVを削除してから実行します。
- `02` の冒頭の「パラメータ」のセル（積立額・銘柄・期間・物価上昇率など）を変えて上から実行し直すと、表・グラフ・`outputs/` のPNGがすべて更新されます。

## 家計簿CSVの仕様（第4回の分析で使う）

`data/sample_kakeibo_student.csv`（メイン）と `data/sample_kakeibo_worker.csv`。**架空のデータ**です。

- 期間：2024年10月〜2026年9月の24か月（前年同月比を出せる）
- 1行＝1件の記録（1か月あたり 学生 約45行、社会人 約55行）
- 文字コード：UTF-8（BOM付き）。Excelで開いても文字化けしない。pandasでは `pd.read_csv(path, encoding="utf-8-sig")`

| 列 | 型 | 内容 |
|---|---|---|
| 日付 | 文字列 `YYYY-MM-DD` | 取引の日付。`pd.to_datetime()` で日付にできる |
| 区分 | `収入` / `支出` | 収入か支出か。**収入・支出の判定はこの列だけで行う** |
| 費目 | 文字列 | 支出：CPIの10大費目（下記）のどれか。収入：人物像ごとに異なる（下記） |
| 金額 | 整数（円） | すべて正の整数（支出もプラスで記録） |
| メモ | 文字列 | 「スーパー」「電気代」など |

支出の費目（消費者物価指数の10大費目）：
食料、住居、光熱・水道、家具・家事用品、被服及び履物、保健医療、交通・通信、教育、教養娯楽、諸雑費

### 人物像の設定

| | student（大学生・メイン） | worker（20代社会人） |
|---|---|---|
| 人物像 | 一人暮らしの大学生 | 一人暮らしの20代社会人 |
| 収入の費目 | 仕送り（毎月1日 6万円）、アルバイト（毎月25日 約5.5万円。夏休み・春休みは多い） | 給与（毎月25日 手取り約22.5万円。毎年4月に2.5%昇給）、賞与（6月・12月 手取り約33万円） |
| 家賃（住居） | 4.8万円 | 7.2万円 |
| 月平均 | 収入 約12.2万円／支出 約11.4万円／収支 約+0.8万円（24か月中5か月は赤字） | 収入 約28.6万円／支出 約19.5万円／収支 約+9.1万円 |

金額に入れた変化：
- 季節：光熱・水道は夏（7〜9月）と冬（12〜3月）に高い、長期休みはアルバイト収入と教養娯楽・交通が増える、4月は新生活で家具・家事用品が増える、4月・10月は教科書代（学生）、12月は食料・諸雑費が増える など
- 物価上昇：食料は年4%、光熱・水道は年3%、その他は年1%のペースでゆるやかに上がる
- 乱数のシードは固定（何回実行しても同じデータ）

人物像を増やすときは、`01` のノートブックの `PROFILES` に辞書を1つ追加して `save_kakeibo("新しいキー")` を実行します。

## データの出典
- 株価・配当・為替：Yahoo! Finance（`yfinance` で取得）。`ACWI`（iShares MSCI ACWI ETF）、`JPY=X`（米ドル/円）
  - オルカン（eMAXIS Slim 全世界株式）は2018年設定で20年分のデータがないため、同じ MSCI ACWI 指数に連動する `ACWI`（2008年3月上場）で代用
- 預金金利：メガバンクの普通預金金利 年0.5%（2026年11月2日から）
- 家計簿CSV：架空のデータ（金額の水準は総務省「家計調査」、日本学生支援機構「学生生活調査」などを参考にした目安）
- 消費者物価指数：e-Stat（総務省統計局）※第4回に使用予定

## 注意
- APIキーなどの機密情報は GitHub に上げない（`.env`、`.streamlit/secrets.toml` は `.gitignore` 済み）
- ファイル名・フォルダ名は英数字にする
