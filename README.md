# みんなの銀行（kakeibo-inflation-app）

物価上昇に適応した貯金管理ができる家計分析Webアプリ。授業「社会情報プロジェクト実習II」のグループ課題です。

- 対象：貯金管理をしたい人（主な想定は若者・学生。どの年代でも使えるようにする）
- 最終目標：Streamlit でWebアプリにし、Streamlit Community Cloud で公開する
- **現在の段階：データ分析の部分（Jupyterノートブック）を作成中**

> ⚠️ 将来の数字は予測ではなく、前提を置いた試算です。投資の結果は保証されず、投資の助言でもありません。

## 分析と担当

| # | 分析 | 担当 | ノートブック |
|---|---|---|---|
| 1 | お金の使い方の分析（月ごとの収支、費目別の割合） | メンバーB | `notebooks/03_spending_analysis.ipynb` |
| 2 | 物価上昇率の計算（e-Statの費目別CPI → `data/cpi_rates.csv`） | メンバーB | `notebooks/04_cpi_rates.ipynb` |
| 2 | 将来の生活費の予測（今・5年後・10年後の生活費の棒グラフ、収支の折れ線グラフ、費目の円グラフ） | メンバーC | `notebooks/05_living_cost_forecast.ipynb` |
| 3 | 貯金・投資のシミュレーション（毎月積立の複利計算、yfinance） | メンバーA | `notebooks/02_savings_investment_simulation.ipynb` |
| - | 架空の家計簿CSV（サンプルデータ） | メンバーA | `notebooks/01_make_sample_kakeibo.ipynb` |
| - | ノートブックのひな形（コピーして使う） | メンバーA | `notebooks/00_template.ipynb` |

- **1つのノートブックは1人だけが編集します**（同じ `.ipynb` を複数人で編集すると git で衝突しやすいため）。
- 新しいノートブックは `00_template.ipynb` をコピーして、上の表の名前に変えて作ります。
- `outputs/` のPNGの名前はノートブックの番号から始めます（例：`03_monthly_balance.png`）。`02` の既存のPNGはそのままです。

## フォルダ構成

```
.
├── CLAUDE.md              # プロジェクトの前提とルール
├── README.md
├── requirements.txt
├── .github/
│   └── pull_request_template.md     # Pull Request のひな形
├── data/
│   ├── sample_kakeibo_student.csv   # 架空の家計簿（大学生）※チームのメイン
│   ├── sample_kakeibo_worker.csv    # 架空の家計簿（20代社会人）
│   ├── cpi_rates.csv                # 費目別の物価上昇率（04で作る）
│   └── cache/                       # yfinanceで取得したデータ（gitに入れない）
├── notebooks/
│   ├── 00_template.ipynb            # ひな形（コピーして使う）
│   ├── 01_make_sample_kakeibo.ipynb
│   ├── 02_savings_investment_simulation.ipynb
│   ├── 03_spending_analysis.ipynb   # メンバーB
│   ├── 04_cpi_rates.ipynb           # メンバーB
│   └── 05_living_cost_forecast.ipynb  # メンバーC
├── outputs/               # グラフのPNG
└── docs/                  # 作業メモ
```

## セットアップ（Windows）

Python 3.12 以降を使います。

```powershell
# 1. リポジトリを取得してフォルダに入る
git clone https://github.com/sakamotosan2525/kakeibo-inflation-app.git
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

## チームでの作業の流れ（git）

`main` から各自のブランチを作って作業し、Pull Request（PR）を出す → メンバーAが確認して `main` に merge します。

### 最初の1回だけ
1. GitHub から届いた招待メール（または https://github.com/sakamotosan2525/kakeibo-inflation-app/invitations ）で **招待を承認**する
2. 上の「[セットアップ（Windows）](#セットアップwindows)」のとおり、**clone して `.venv` を作る**

### 毎回の作業（コマンドの場合）
ブランチ名は **`メンバーの記号/内容`**（記号は小文字の a・b・c）にします（例：`b/spending`、`c/living-cost`）。

```powershell
git switch main                  # 1. main に移る
git pull                         # 2. main を最新にする
git switch -c b/spending         # 3. 自分のブランチを作って移る
# 4. 作業する（自分のノートブックだけを編集）
git status                       # 5. 変更したファイルを確認
git add notebooks/03_spending_analysis.ipynb outputs/03_monthly_balance.png   # 6. 自分のファイルだけ追加
git commit -m "03：月ごとの収支を集計"                                         # 7. コミット（日本語でOK）
git push -u origin b/spending                                                 # 8. GitHub に送る
```

9. GitHub のリポジトリのページで「Compare & pull request」→ base が `main` になっていることを確認して **Pull Request を作る**
10. メンバーAが確認して `main` に merge する（直してほしい点があればPRにコメントします。同じブランチで直して commit → `git push` すればPRに反映されます）

merge された後に次の作業をするときは、また 1. から（新しいブランチを作る）。

### main の更新を自分のブランチに取り込む
他の人の作業が `main` に merge されて、それを使いたいとき（例：`data/cpi_rates.csv` ができた）：

```powershell
git switch main
git pull
git switch b/spending            # 自分のブランチに戻る
git merge main                   # main の更新を取り込む
```

### VS Code の「ソース管理」画面でやる場合
コマンドに慣れていない人は、VS Code の画面でも同じことができます（左の分岐のアイコン、または `Ctrl+Shift+G`）。

| やること | VS Code での操作 |
|---|---|
| main を最新にする | 左下のブランチ名をクリック → `main` を選ぶ → ソース管理の「…」→「プル」 |
| ブランチを作る | 左下のブランチ名をクリック →「新しいブランチの作成」→ `b/spending` などと入力 |
| 自分のファイルだけ追加 | 「変更」の一覧で、**自分のファイルの右の「＋」だけ**を押す（一覧の見出しの「＋」は全部追加になるので押さない） |
| コミット | 上の欄にメッセージを書いて「コミット」 |
| push | 「ブランチの発行」（2回目からは「変更の同期」） |
| 変更を戻す | 戻したいファイルの右の「↶（変更を破棄）」 |
| main を取り込む | main を最新にしてから自分のブランチに戻る →「…」→「ブランチ」→「ブランチをマージ…」→ `main` |

Pull Request は GitHub のページで作ります（上の 9.）。

### 衝突を防ぐルール
- **他人のノートブックは編集しない**（1つのノートブックは1人だけが編集する）
- **`git add .` は使わない**（関係ないファイルまで入るため。ファイル名を指定して add する）
- 他人のノートブックを試しに実行して差分が出たら、`git restore <ファイル>` で元に戻す（例：`git restore notebooks/02_savings_investment_simulation.ipynb`）
- **`main` に直接 push しない**（必ずブランチ → Pull Request）
- コミットの前に、ノートブックの「再起動」→「すべてを実行」で**上から順にエラーなく動くか**確かめる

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

## データの受け渡し（CSV）

ノートブックどうしでデータを渡すときは、**`data/` に CSV を保存して、使う側がそれを読み込みます**（他人のノートブックの変数や関数を直接使わない）。
受け渡しのCSVが増えたら、ここに仕様を追記します。

### `data/cpi_rates.csv`（費目別の物価上昇率）※案（チームで確認して確定）

- 作る：`04_cpi_rates.ipynb`（メンバーB） → 読む：`05_living_cost_forecast.ipynb`（メンバーC）、`02_savings_investment_simulation.ipynb`（メンバーA）
- 文字コード：UTF-8（BOM付き）。保存は `df.to_csv(path, index=False, encoding="utf-8-sig")`、読み込みは `pd.read_csv(path, encoding="utf-8-sig")`
- 行：10大費目（食料、住居、光熱・水道、家具・家事用品、被服及び履物、保健医療、交通・通信、教育、教養娯楽、諸雑費）と「総合」の11行

| 列 | 型 | 内容 |
|---|---|---|
| 費目 | 文字列 | 10大費目のどれか、または「総合」 |
| 低め | 小数 | 物価上昇率（年率）の低めのシナリオ。`0.02` ＝ 年2% |
| ふつう | 小数 | 同じく、ふつうのシナリオ |
| 高め | 小数 | 同じく、高めのシナリオ |

```
費目,低め,ふつう,高め
食料,0.0xx,0.0xx,0.0xx
...
総合,0.0xx,0.0xx,0.0xx
```

- 期間・出典（e-Statの表の名前）・3パターンの決め方は、メンバーBが `04` で決めてここに追記する
  - 期間：（未定）
  - 出典：（未定）
  - 低め・ふつう・高めの決め方：（未定）
- `02` は後で「総合」の行を `INFLATION_SCENARIOS` に使う予定

## データの出典
- 株価・配当・為替：Yahoo! Finance（`yfinance` で取得）。`ACWI`（iShares MSCI ACWI ETF）、`JPY=X`（米ドル/円）
  - オルカン（eMAXIS Slim 全世界株式）は2018年設定で20年分のデータがないため、同じ MSCI ACWI 指数に連動する `ACWI`（2008年3月上場）で代用
- 預金金利：メガバンクの普通預金金利 年0.5%（2026年11月2日から）
- 家計簿CSV：架空のデータ（金額の水準は総務省「家計調査」、日本学生支援機構「学生生活調査」などを参考にした目安）
- 消費者物価指数：e-Stat（総務省統計局）※第4回に `04_cpi_rates.ipynb` で使用予定

## 注意
- APIキーなどの機密情報は GitHub に上げない（`.env`、`.streamlit/secrets.toml` は `.gitignore` 済み）
- ファイル名・フォルダ名は英数字にする
