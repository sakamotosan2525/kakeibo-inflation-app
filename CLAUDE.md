# CLAUDE.md（プロジェクトの前提とルール）

授業「社会情報プロジェクト実習II」のグループ課題。以後の作業ではこのファイルの内容を必ず守ること。

## テーマ
- **みんなの銀行**：物価上昇に適応した貯金管理ができる家計分析Webアプリ
- 対象：貯金管理をしたい人。主な想定は若者・学生だが、どの年代でも使えるようにする
- 最終的には Streamlit でWebアプリにし、GitHub連携の Streamlit Community Cloud で公開する
- **今はWebアプリではなく、データ分析の部分だけを作る段階**

## 分析と担当（他のメンバーの担当分は作らない）
1. お金の使い方の分析（pandasで月ごとの収支と費目別の割合を集計）：メンバーB（第4回）
   - `notebooks/03_spending_analysis.ipynb`（メンバーB）
2. 将来の生活費の予測（e-Statの費目別の消費者物価指数から上昇率を出し、5年後・10年後の生活費を計算）：メンバーB・メンバーC（第4回）
   - `notebooks/04_cpi_rates.ipynb`（メンバーB）：費目別CPIから物価上昇率を計算し `data/cpi_rates.csv` に保存
   - `notebooks/05_living_cost_forecast.ipynb`（メンバーC）：今・5年後・10年後の生活費の予測と棒グラフ、収支の折れ線グラフ、費目の円グラフ
3. 貯金・投資のシミュレーション（numpyで毎月積立の複利計算、yfinanceの過去データから投資の仮の年率を決める）：メンバーA（第3回）
   - `notebooks/02_savings_investment_simulation.ipynb`（メンバーA）。`01_make_sample_kakeibo.ipynb`（架空の家計簿CSV）、`00_template.ipynb`（ひな形）もメンバーA

## データの前提
- 費目は消費者物価指数（CPI）の10大費目に合わせる：
  食料、住居、光熱・水道、家具・家事用品、被服及び履物、保健医療、交通・通信、教育、教養娯楽、諸雑費
- 物価上昇率は「低め・ふつう・高め」の3パターンのシナリオで扱う
- 将来の数字は**予測ではなく前提を置いた試算**として示す
- 投資の結果は**保証されず、助言でもない**ことを必ず明記する
- データの出典を明記する

## ルール
- 分析プログラムは `.ipynb` で作る（`.py` の分析プログラムは作らない）
- 後で Streamlit に移しやすいように、**計算の関数とグラフの関数を分けて**ノートブック内に定義する
- APIキーなどの機密情報は GitHub に上げない（`.env`、`.streamlit/secrets.toml` は `.gitignore` 済み）
- ノートブックはメンバーごとに分ける（同じ `.ipynb` を複数人で編集すると git で衝突しやすいため）
- ファイル名・フォルダ名は英数字にする
- 新しいノートブックは `notebooks/00_template.ipynb` をコピーして作る。`outputs/` のPNG名はノートブックの番号から始める（例：`03_monthly_balance.png`）

### gitのルール（Claude Code で作業するときも必ず守る）
- 「自分」＝ Claude Code を使っているメンバー。誰の作業か分からないときは、編集する前に利用者にメンバーの記号（A・B・C）と担当のノートブックを確認する
- ブランチは作らず、`main` で直接作業して commit・push する（チームで決定）
- **作業前と push 前に必ず `git pull` して `main` を最新にする**（他のメンバーの push との衝突を防ぐため）。push が拒否されたら `git pull` してから push し直す
- **自分の担当のノートブックと、そのノートブックが出すPNG・CSVだけ**をコミットする。`git add .` / `git add -A` は使わず、ファイル名を指定して add する
- **他人の担当のノートブックは編集もコミットもしない**。実行して差分が出たら `git restore <ファイル>` で戻す
- ノートブック間のデータの受け渡しは、README の「データの受け渡し（CSV）」の仕様の CSV で行う（他人のノートブックのコードを書き換えたりコピーしたりしない）
- コミット前に「再起動」→「すべてを実行」で上からエラーなく動くことを確かめる

## 技術メモ
- 仮想環境：プロジェクト直下の `.venv`（Python 3.12）
- グラフの日本語表示は `matplotlib-fontja`（`import matplotlib_fontja`）。`japanize-matplotlib` は Python 3.12 以降でエラーになるので使わない
- フォルダ：`data/`（CSV）、`data/cache/`（yfinance取得データ。gitに入れない）、`notebooks/`、`outputs/`（グラフPNG）、`docs/`（作業メモ）
- 各セルの前に日本語のMarkdown、計算式には日本語コメント、関数にはdocstring。グラフ関数は Figure を返し outputs/ にPNG保存
