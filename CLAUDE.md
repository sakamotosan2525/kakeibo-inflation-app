# CLAUDE.md（プロジェクトの前提とルール）

授業「社会情報プロジェクト実習II」のグループ課題。以後の作業ではこのファイルの内容を必ず守ること。

## テーマ
- **みんなの銀行**：物価上昇に適応した貯金管理ができる家計分析Webアプリ
- 対象：貯金管理をしたい人。主な想定は若者・学生だが、どの年代でも使えるようにする
- Streamlit でWebアプリにし、GitHub連携の Streamlit Community Cloud で**公開している**：https://kakeibo-inflation-app.streamlit.app/ （リポジトリは public）
- main に merge すると、公開中のアプリも自動で更新される。merge の前に `pytest` と `streamlit run main.py` で確かめる

## メンバー
- A（リーダー）、B、C、D（Dはアプリの段階から参加）
- ファイルやコメントには実名を書かず、A〜D の記号で書く

## 画面と担当（`main.py` の st.navigation の順）

| 画面（メニュー名） | ファイル | 担当 | 使う関数 |
|---|---|---|---|
| 入口・共通のサイドバー | `main.py` | A | `src/state.py`、`src/ui.py` |
| ホーム（今月のまとめ） | `app_pages/home.py` | A | 各画面の関数 |
| 家計簿の入力 | `app_pages/kakeibo_input.py` | A（明細CSVの取り込みはC） | `src/data_io.py`、`src/statement_import.py` |
| 家計簿の分析 | `app_pages/kakeibo_analysis.py` | B（集計）・C（グラフ） | `src/spending.py`、`src/spending_charts.py` |
| 自分の物価上昇率 | `app_pages/my_inflation.py` | B | `src/cpi.py` |
| 将来の生活費 | `app_pages/living_cost.py` | C（家族構成の変化はD） | `src/living_cost.py`、`src/household.py` |
| 貯金・投資の試算 | `app_pages/savings.py` | A | `src/savings.py` |
| 使い方・出典 | `app_pages/guide.py` | B | － |

## 関数（`src/`）と担当

| ファイル | 担当 | 内容 | 移す元のノートブック |
|---|---|---|---|
| `constants.py` | A | パス、家計簿の列、10大費目、データの選択肢、注意書き | － |
| `settings.py` | A | 秘密情報の読み込み `get_secret(name)` | － |
| `data_io.py` | A | 家計簿の読み込み・形をそろえる・CSVの変換 | － |
| `state.py` | A | `st.session_state` の共通関数 | － |
| `ui.py` | A | 共通の表示（`require_kakeibo`、`show_placeholder`、`show_disclaimer`、`apply_common_style`） | － |
| `chart_style.py` | A | グラフの決まり（色・字の大きさ・数字の書き方、共通の見た目を付ける `style_chart`） | － |
| `savings.py` | A | 貯金・投資の計算とグラフ | `02_savings_investment_simulation.ipynb` |
| `spending.py` | B | 月ごとの収支、費目別の割合、前月比・前年同月比 | `03_horie_spending_and_cpi.ipynb` |
| `cpi.py` | B | CPIの取得と物価上昇率、3パターン、自分の物価上昇率 | `03_horie_spending_and_cpi.ipynb` |
| `spending_charts.py` | C | 収支の折れ線グラフ、費目の円グラフ | `living_cost_forecast.ipynb` |
| `living_cost.py` | C | 今・5年後・10年後の生活費 | `living_cost_forecast.ipynb` |
| `statement_import.py` | C（優先順位2） | 銀行・カードの明細CSVの取り込み | － |
| `household.py` | D | 家族構成（大人・子供・犬・猫）の変化による生活費の試算 | － |
| `tests/test_pages.py` | D（ひな形はA） | 全画面が例外なく動くかの確認、例外対応のテスト | － |

## ノートブック（データ分析。これまでどおり `.ipynb` のまま残す）
- `notebooks/00_template.ipynb`（ひな形）、`01_make_sample_kakeibo.ipynb`（架空の家計簿CSV）、`02_savings_investment_simulation.ipynb`：メンバーA
- `notebooks/03_horie_spending_and_cpi.ipynb`：メンバーB（お金の使い方の分析、費目別CPIの物価上昇率）
- `notebooks/living_cost_forecast.ipynb`：メンバーC（将来の生活費の予測）

## データの前提
- 費目は消費者物価指数（CPI）の10大費目に合わせる：
  食料、住居、光熱・水道、家具・家事用品、被服及び履物、保健医療、交通・通信、教育、教養娯楽、諸雑費
- 収入の費目は `src/constants.py` の `INCOME_CATEGORIES`（給与・賞与・アルバイト・仕送り・奨学金・その他）。入力画面のプルダウンはこの中から選ぶ。CSVを読み込むときは、これ以外の収入の費目も残す（支出の費目が10大費目にない行は読み飛ばす）
- 金額は1円〜1,000万円の整数（`AMOUNT_MIN`・`AMOUNT_MAX`）。固定費は家計簿とは別のCSV（区分・費目・金額・メモ）で保存する
- 物価上昇率は「低め・ふつう・高め」の3パターンのシナリオで扱う
  - 仮の値（低め1%・ふつう2%・高め3%）は `src/constants.py` の `INFLATION_PATTERNS`（初期値は `INFLATION_PATTERN_DEFAULT`）。B の `src/cpi.py` ができるまではこれを使い、できたら差し替える（CPIを取得できないときの予備にも使う）
- 将来の数字は**予測ではなく前提を置いた試算**として示す
- 投資の結果は**保証されず、助言でもない**ことを必ず明記する
- データの出典を明記する

## データの保存（サーバーに保存しない）
- 利用者の家計簿は `st.session_state` にだけ置く（各画面は `src/state.py` の関数を使い、session_state を直接さわらない）
- 利用者の手元への保存は CSV のダウンロード、次回はアップロードで読み込む（`src/data_io.py`）
- サンプルの家計簿（`data/sample_kakeibo_*.csv`）は架空のデータ。本物の家計簿・明細はコミットしない（試すときは `data/user/` に置く。`.gitignore` 済み）

## 秘密情報
- APIキーなどは GitHub に上げない（`.env`、`.streamlit/secrets.toml` は `.gitignore` 済み）
- 読み込みは `src/settings.py` の `get_secret(name)`（st.secrets → 環境変数 → 空文字 の順）
- e-Stat のアプリケーションIDの名前は `ESTAT_APP_ID` で統一する
- 手元では `.streamlit/secrets.toml.example` を `secrets.toml` にコピーして値を入れる。公開時は Community Cloud の Secrets に貼る

## 関数の決まり（`src/` の各ファイルのdocstringにも同じことを書いている）
- 家計簿は「日付・区分・費目・金額・メモ」の列のDataFrameで受け取る（日付は日付型、金額は整数、支出もプラスの値。列名は `src/constants.py` の定数を使う）
- 計算の関数とグラフの関数を分ける。`src/` の関数の中では `st.` を使わない（例外：データを取得する関数に付ける `@st.cache_data` と、Aの共通部分 `src/settings.py`・`src/state.py`・`src/ui.py`）
- グラフの関数は Altair のグラフ（`alt.Chart`）を返すだけにする。画面では `st.altair_chart(..., width="stretch")` で出す。色・字の大きさ・数字の書き方は `src/chart_style.py` を使う
- ファイルのパスは `src/constants.py` の定数（`DATA_DIR`、`CACHE_DIR` など）を使う（今いるフォルダに頼らない）
- 関数には日本語のdocstring、計算式には日本語のコメントを書く
- 家計簿のデータを使う画面は、最初に `df = require_kakeibo()` を呼ぶ

## ルール
- アプリのコード（`main.py`、`app_pages/`、`src/`、`tests/`）は `.py` で作る。ノートブックの分析は `.ipynb` のまま残す（新しい分析を `.py` で作らない）
- 他人のノートブックのコードはコピーしない。ノートブックの関数を `src/` に移すのは、そのノートブックの担当者
- 自分の担当の `app_pages/`・`src/` のファイルだけを変更する
- ファイル名・フォルダ名は英数字にする（画面の日本語名は `st.Page` の title で付ける）
- ライブラリは `requirements.txt` で共有し、バージョンは固定しない
- ノートブックのルール（これまでどおり）
  - ノートブックはメンバーごとに分ける（同じ `.ipynb` を複数人で編集すると git で衝突しやすいため）
  - 新しいノートブックは `notebooks/00_template.ipynb` をコピーして作る。`outputs/` のPNG名はノートブックの番号から始める
  - 他人のノートブックを実行して差分が出たら `git restore <ファイル>` で戻す
  - ノートブック間のデータの受け渡しは、README の「データの受け渡し（CSV）」の仕様の CSV で行う
  - コミット前に「再起動」→「すべてを実行」で上からエラーなく動くことを確かめる

### gitの流れ（授業の「共同開発の基本的な手順」。Claude Code で作業するときも必ず守る）
- 「自分」＝ Claude Code を使っているメンバー。誰の作業か分からないときは、編集する前に利用者にメンバーの記号（A・B・C・D）と担当のファイルを確認する
- **リーダー（A）**：main を管理し、メンバーの Pull Request を確認して merge する
- **メンバー**：作業前に main を pull → 自分の作業用のブランチを作る（例：`feature/b-spending`）→ 自分の担当のファイルだけ作る・直す → ブランチを push → main への Pull Request を作る → merge 後に main を pull して手元を更新する
- **全員**：main を直接編集・push しない。作業を始める前と merge の後に main を最新にする。`.venv` は上げない
- `git add .` / `git add -A` は使わず、ファイル名を指定して add する
- Pull Request の前に `pytest` が通り、`streamlit run main.py` で自分の画面がエラーなく動くことを確かめる
- merge はリーダー（A）が行う（Claude Code は merge しない）

## 技術メモ
- 仮想環境：プロジェクト直下の `.venv`（Python 3.12）
- 起動：`streamlit run main.py`、テスト：`pytest`（`pytest.ini` で `src` を import できるようにしている）
- 画面のフォルダは `app_pages/`。`pages/` という名前にすると Streamlit が古い方式の複数画面だと判定し、起動直後にメニューが英語名で出るなどするので使わない
- サイドバーの選択は、保存用のキーとウィジェット用のキーを分けて `on_change` で写している（画面を切り替えても値が消えないようにするため。`src/state.py`）
- ノートブックのグラフの日本語表示は `matplotlib-fontja`（`import matplotlib_fontja`）。`japanize-matplotlib` は Python 3.12 以降でエラーになるので使わない
- フォルダ：`data/`（CSV）、`data/cache/`（yfinance取得データ。gitに入れない）、`data/user/`（個人の家計簿。gitに入れない）、`notebooks/`、`outputs/`（ノートブックのグラフPNG）、`app_pages/`、`src/`、`tests/`、`docs/`（作業メモ）
- ノートブック：各セルの前に日本語のMarkdown、計算式には日本語コメント、関数にはdocstring
