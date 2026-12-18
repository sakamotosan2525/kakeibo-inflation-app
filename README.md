# みんなの銀行（kakeibo-inflation-app）

物価上昇に適応した貯金管理ができる家計分析Webアプリ。授業「社会情報プロジェクト実習II」のグループ課題です。

**アプリ：https://kakeibo-inflation-app.streamlit.app/** （Streamlit Community Cloud で公開中）

- 対象：貯金管理をしたい人（主な想定は若者・学生。どの年代でも使えるようにする）
- Streamlit でWebアプリにし、Streamlit Community Cloud で公開している（main に merge すると公開中のアプリも自動で更新される）
- 家計簿のデータは**サーバーに保存しません**。入力した家計簿はブラウザを開いている間だけ保持し、CSVでダウンロードして自分のPCに保存、次回はアップロードで読み込みます

> ⚠️ 将来の数字は予測ではなく、前提を置いた試算です。投資の結果は保証されず、投資の助言でもありません。

## 画面と担当

メンバーは A（リーダー）・B・C・D です。

| 画面（メニュー名） | ファイル | 担当 | 使う関数（`src/`） | 作る内容 |
|---|---|---|---|---|
| （入口・共通のサイドバー） | `main.py` | A | `state.py`、`ui.py` | 画面の切り替え、使うデータ・対象の月の選択 |
| ホーム（今月のまとめ） | `app_pages/home.py` | A | 各画面の関数 | 選んだ月の収入・支出・収支、自分の物価上昇率、10年後の生活費、貯金・投資の試算結果、各画面へのリンク |
| 家計簿の入力 | `app_pages/kakeibo_input.py` | A（明細CSVの取り込みはC） | `data_io.py`、`statement_import.py` | 1か月分の表での入力、CSVのダウンロード・アップロード、二重入力の確認、明細CSVの取り込み（優先順位2） |
| 家計簿の分析 | `app_pages/kakeibo_analysis.py` | B（集計）・C（グラフ） | `spending.py`、`spending_charts.py` | 月ごとの収支の折れ線グラフ、費目別の割合、前月比・前年同月比 |
| 自分の物価上昇率 | `app_pages/my_inflation.py` | B | `cpi.py` | 全国の物価上昇率、自分の物価上昇率との比較、費目ごとの押し上げ、低め・ふつう・高め |
| 将来の生活費 | `app_pages/living_cost.py` | C（家族構成の変化はD） | `living_cost.py`、`household.py` | 今・5年後・10年後の生活費の比較、費目別の内訳、家族構成（大人・子供・犬・猫）が変わったときの生活費の試算 |
| 貯金・投資の試算 | `app_pages/savings.py` | A | `savings.py` | 毎月積立の貯金・投資の金額と実質の価値、推移のグラフ |
| 使い方・出典 | `app_pages/guide.py` | B | － | 使い方の手順、試算の前提、データの出典 |

共通の部品（A）：`src/constants.py`（パス・列名・費目・注意書き）、`src/settings.py`（秘密情報）、`src/data_io.py`（家計簿の読み込み・CSV）、`src/state.py`（session_state）、`src/ui.py`（共通の表示）。
テスト：`tests/test_pages.py`（ひな形はA、以後はDが書き足す）。

### ノートブック（データ分析。`.ipynb` のまま残す）

| 分析 | 担当 | ノートブック |
|---|---|---|
| ひな形・架空の家計簿CSV・貯金と投資のシミュレーション | A | `00_template.ipynb`、`01_make_sample_kakeibo.ipynb`、`02_savings_investment_simulation.ipynb` |
| お金の使い方の分析・費目別CPIの物価上昇率 | B | `03_horie_spending_and_cpi.ipynb` |
| 将来の生活費の予測 | C | `living_cost_forecast.ipynb` |

## フォルダ構成

```
.
├── main.py                  # アプリの入口（st.navigation と共通のサイドバー）
├── app_pages/               # 画面（1ファイル＝1画面）
│   ├── home.py              # ホーム（今月のまとめ）（A）
│   ├── kakeibo_input.py     # 家計簿の入力（A）
│   ├── kakeibo_analysis.py  # 家計簿の分析（B・C）
│   ├── my_inflation.py      # 自分の物価上昇率（B）
│   ├── living_cost.py       # 将来の生活費（C）
│   ├── savings.py           # 貯金・投資の試算（A）
│   └── guide.py             # 使い方・出典（B）
├── src/                     # 計算・グラフ・共通の関数
│   ├── constants.py  settings.py  data_io.py  state.py  ui.py  savings.py   # A
│   ├── spending.py  cpi.py                                                   # B
│   ├── spending_charts.py  living_cost.py  statement_import.py               # C
│   └── household.py                                                          # D
├── tests/
│   ├── conftest.py
│   └── test_pages.py        # 全画面が例外なく動くかの確認
├── .streamlit/
│   └── secrets.toml.example # 秘密情報の書き方の見本（secrets.toml は上げない）
├── data/
│   ├── sample_kakeibo_student.csv   # 架空の家計簿（大学生）
│   ├── sample_kakeibo_worker.csv    # 架空の家計簿（20代社会人）
│   ├── cache/               # yfinanceで取得したデータ（gitに入れない）
│   └── user/                # 個人の家計簿CSVを置く場所（gitに入れない）
├── notebooks/               # データ分析のノートブック
├── outputs/                 # ノートブックのグラフPNG
├── docs/                    # 作業メモ
├── requirements.txt
├── pytest.ini
├── CLAUDE.md                # プロジェクトの前提とルール
└── .github/pull_request_template.md
```

## セットアップ（Windows・初めての人向け）

Python 3.12 を使います。

```powershell
# 1. リポジトリを取得してフォルダに入る
git clone https://github.com/sakamotosan2525/kakeibo-inflation-app.git
cd kakeibo-inflation-app

# 2. 仮想環境を作って有効にする
py -3.12 -m venv .venv
.venv\Scripts\activate

# 3. ライブラリを入れる（ライブラリが増えたときも、pull の後にこれを実行する）
python -m pip install --upgrade pip
pip install -r requirements.txt
```

macOS の場合は `python3 -m venv .venv` → `source .venv/bin/activate` です。

e-Stat の API を使う画面を手元で動かすときは、`.streamlit/secrets.toml.example` を `.streamlit/secrets.toml` にコピーして `ESTAT_APP_ID` を入れます（`secrets.toml` は GitHub に上げません。環境変数 `ESTAT_APP_ID` でも可）。

## 実行方法

### アプリ
```powershell
.venv\Scripts\activate
streamlit run main.py
```
ブラウザで http://localhost:8501 が開きます。止めるときはターミナルで `Ctrl+C`。
左のサイドバーで「使うデータ」（サンプル：大学生／サンプル：社会人／自分のデータ）と「対象の月」を選びます。

### テスト
```powershell
pytest
```
`tests/test_pages.py` が、7つの画面 × 3通りのデータで例外が出ないかを確かめます。

### ノートブック
VS Code で `notebooks/` の `.ipynb` を開き、右上の「カーネルの選択」→「Python 環境」→ **`.venv`** を選んで「すべて実行」します。
コマンドの場合は `cd notebooks` → `..\.venv\Scripts\python.exe -m nbconvert --to notebook --execute --inplace <ノートブック名>`（`jupyter nbconvert` だと別の Python が呼ばれることがある）。

- `02` を初めて実行すると、yfinance で株価・為替を取得して `data/cache/` に保存します（2回目以降はそれを読み込む）。

## チームでの作業の流れ（git）

授業の「共同開発の基本的な手順」に合わせて、**ブランチで作業し、Pull Request を出し、リーダー（A）が merge します**。

- **リーダー（A）**：main を管理し、メンバーの Pull Request を確認して merge する
- **メンバー**：作業前に main を pull → 自分の作業用のブランチを作る → 自分の担当のファイルだけ作る・直す → ブランチを push → main への Pull Request を作る → merge 後に main を pull して手元を更新する
- **全員**：main を直接編集・push しない。作業を始める前と merge の後に main を最新にする。`.venv` は上げず、`requirements.txt` でライブラリを共有する

### 最初の1回だけ
1. GitHub から届いた招待メール（または https://github.com/sakamotosan2525/kakeibo-inflation-app/invitations ）で **招待を承認**する
2. 上の「セットアップ（Windows・初めての人向け）」のとおり、**clone して `.venv` を作る**

### 毎回の作業（コマンドの場合。例：メンバーBが集計を作る）
```powershell
.venv\Scripts\activate                # 0. 仮想環境を有効にする（Mac は source .venv/bin/activate。忘れるとライブラリが .venv の外に入る）
git switch main                       # 1. main に移る
git pull                              # 2. main を最新にする（作業前に必ず）
pip install -r requirements.txt       #    （ライブラリが増えていたら入る）
git switch -c feature/b-spending      # 3. 自分の作業用のブランチを作る（2回目以降は git switch feature/b-spending）
# 4. 自分の担当のファイルだけ作る・直す（例：src/spending.py、app_pages/kakeibo_analysis.py の集計の部分）
streamlit run main.py                 # 5. 自分の画面がエラーなく動くか確かめる（動き続けるので、確かめたら Ctrl+C で止める）
pytest                                #    止めてからテストが通るか確かめる
git status                            # 6. 変更したファイルを確認
git add src/spending.py app_pages/kakeibo_analysis.py   # 7. 自分のファイルだけ追加（git add . は使わない）
git commit -m "家計簿の集計：月ごとの収支を作った"    # 8. コミット（日本語でOK）
git push -u origin feature/b-spending  # 9. ブランチを GitHub に送る
```
10. GitHub のリポジトリの画面に出る「Compare & pull request」を押し、base が `main` になっていることを確かめて、ひな形の項目を埋めて Pull Request を作る（`gh pr create` でも可）
11. リーダー（A）が確認して merge したら、`git switch main` → `git pull` で手元を更新する。次の作業は 3. から新しいブランチで始める

- ブランチ名の例：`feature/a-input`、`feature/b-spending`、`feature/b-cpi`、`feature/c-charts`、`feature/c-living-cost`、`feature/d-tests`
- `git pull` で「CONFLICT（衝突）」と出たら、自分で直そうとせずにチームに相談します（自分の担当のファイルだけを変更していれば、ふつうは起きません）。

### VS Code の「ソース管理」画面でやる場合
| やること | VS Code での操作 |
|---|---|
| main を最新にする | 左下のブランチ名をクリック → `main` を選ぶ → ソース管理の「…」→「プル」 |
| ブランチを作る | 左下のブランチ名をクリック →「新しいブランチの作成」→ 名前（例：`feature/b-spending`）を入れる |
| 自分のファイルだけ追加 | 「変更」の一覧で、**自分のファイルの右の「＋」だけ**を押す（見出しの「＋」は全部追加になるので押さない） |
| コミット | 上の欄にメッセージを書いて「コミット」 |
| push | 「ブランチの発行」（2回目以降は「変更の同期」） |
| 変更を戻す | 戻したいファイルの右の「↶（変更を破棄）」 |

### 衝突を防ぐルール
- **自分の担当の `app_pages/`・`src/` のファイルだけを変更する**（他人のファイル・ノートブックは編集しない）
- **`git add .` は使わない**（ファイル名を指定して add する）
- 他人のノートブックを試しに実行して差分が出たら、`git restore <ファイル>` で元に戻す
- **2人が触るファイル（`app_pages/kakeibo_analysis.py`：B の集計と C のグラフ）は、どちらが先に書くかを決めておく**。先の人の Pull Request が merge されてから、もう1人が main を pull して書き足す（同時に変えると衝突しやすい）
- 共通の部品（`src/constants.py` など A のファイル）に足してほしいものがあれば、Pull Request のコメントやチームで A に頼む

## 公開の手順（Streamlit Community Cloud）

リーダー（A）が、リポジトリを public にしてから行います。

1. https://share.streamlit.io に GitHub のアカウントでログインする
2. 「Create app」から GitHub のリポジトリのアプリを作る
3. Repository：`sakamotosan2525/kakeibo-inflation-app`、Branch：`main`、**Main file path：`main.py`**
4. 「Advanced settings」で **Python のバージョンに 3.12** を選び、**Secrets** に次のように貼る（値は e-Stat のアプリケーションID）
   ```toml
   ESTAT_APP_ID = "ここにアプリケーションID"
   ```
5. 「Deploy」を押す。以後は main に merge するたびに自動で更新される

- 公開されるので、ファイルやコメントに実名・APIキー・本物の家計簿データを書かない（メンバーは A〜D の記号で書く）

## 家計簿CSVの仕様（アプリの家計簿も同じ形）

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

アプリでは `src/data_io.py` の `normalize_kakeibo()` でこの形（日付は日付型、金額は整数）にそろえます。利用者がダウンロードするCSVも同じ形です。

人物像を増やすときは、`01` のノートブックの `PROFILES` に辞書を1つ追加して `save_kakeibo("新しいキー")` を実行します。

### 固定費CSVの仕様（アプリの「固定費の登録」でダウンロード）

家計簿とは別のCSVです。ファイル名の例：`fixed_costs_20261120.csv`

- 文字コード：UTF-8（BOM付き）。読み込みは Shift_JIS（Excelで保存したCSV）にも対応
- 1行＝1件の固定費（家賃、スマホ代、サブスク、仕送りなど）

| 列 | 型 | 内容 |
|---|---|---|
| 区分 | `収入` / `支出` | 家計簿と同じ |
| 費目 | 文字列 | 支出：10大費目のどれか。収入：給与・賞与・アルバイト・仕送り・奨学金・その他 |
| 金額 | 整数（円） | 1円〜1,000万円 |
| メモ | 文字列 | 「家賃」「スマホ」など（空でもよい）|

### アプリでの保存・読み込みの流れ

データはサーバーに保存しません（`st.session_state` にだけ置き、ブラウザを閉じると消えます）。

1. 「家計簿の入力」で年月を選び、収入と支出の表に入力して「この月の分を保存」→「自分のデータ」に入り、使うデータも「自分のデータ」に切り替わる
   - 入力した行の日付はその月の1日。その月のデータがもうあるときは「上書き」か「追加」を選ぶ
   - 固定費を登録していれば、まだ入力していない月の表に最初から入る（入力済みの月は「固定費を反映」ボタンで、同じ行がないものだけ足す）
2. 閉じる前に「ファイルで保存・読み込み」で、家計簿と固定費を1つのExcel（例：`kakeibo_20261120.xlsx`。シート「家計簿」「固定費」）でダウンロードする。CSV（家計簿・固定費の2つのファイル）でもダウンロードできる（未ダウンロードの間はサイドバーに注意が出る）
3. 次回は、ダウンロードしたExcel（またはCSV）を選んで「読み込む」
   - Excelのときは、固定費のシートに行があれば今の固定費と置きかえる（空なら今の固定費はそのまま）
   - 日付・金額が読めない行、区分が「収入」「支出」以外の行、支出の費目が10大費目にない行は読み飛ばし、件数を表示する
   - 読み込む月が自分のデータにもうあるときは「上書き」か「追加」を選ぶ

## データの受け渡し（CSV）

（ノートブックの段階の決まり）ノートブックどうしでデータを渡すときは、**`data/` に CSV を保存して、使う側がそれを読み込みます**（他人のノートブックの変数や関数を直接使わない）。
受け渡しのCSVが増えたら、ここに仕様を追記します。

### `data/cpi_rates.csv`（費目別の物価上昇率）※案（チームで確認して確定）

- 作る：`03_horie_spending_and_cpi.ipynb`（メンバーB） → 読む：`living_cost_forecast.ipynb`（メンバーC）、`02_savings_investment_simulation.ipynb`（メンバーA）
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

- 期間・出典（e-Statの表の名前）・3パターンの決め方は、メンバーBが `03_horie_spending_and_cpi.ipynb` で決めてここに追記する
  - 期間：（未定）
  - 出典：（未定）
  - 低め・ふつう・高めの決め方：（未定）
- `02` は後で「総合」の行を `INFLATION_SCENARIOS` に使う予定

## データの出典
- 株価・配当・為替：Yahoo! Finance（`yfinance` で取得）。`ACWI`（iShares MSCI ACWI ETF）、`SPY`（SPDR S&P500 ETF、ドル建て）、`^N225`（日経平均株価、円建て。配当を含まない）、`JPY=X`（米ドル/円）
  - オルカン（eMAXIS Slim 全世界株式）は2018年設定で20年分のデータがないため、同じ MSCI ACWI 指数に連動する `ACWI`（2008年3月上場）で代用
- 預金金利：メガバンクの普通預金金利 年0.5%（2026年11月2日から）
- 家計簿CSV：架空のデータ（金額の水準は総務省「家計調査」、日本学生支援機構「学生生活調査」などを参考にした目安）
- 消費者物価指数：e-Stat（総務省統計局）（`03_horie_spending_and_cpi.ipynb`、アプリでは `src/cpi.py`）

## 注意
- APIキーなどの機密情報は GitHub に上げない（`.env`、`.streamlit/secrets.toml` は `.gitignore` 済み。書き方は `.streamlit/secrets.toml.example`）
- 本物の家計簿・明細のCSVは GitHub に上げない（`data/user/` に置けば `.gitignore` 済み）
- ファイル名・フォルダ名は英数字にする
