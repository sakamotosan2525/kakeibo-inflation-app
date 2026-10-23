# 第4回 作業メモ（メンバーA）— グループシート記入用

日付：2026-10-23　担当：メンバーA（チームで作業するためのリポジトリの準備）

## 実施内容と結果

### 1. チームでの作業の進め方を決めた
- 進め方：`main` から各自ブランチを作る → Pull Request → メンバーAが確認して `main` に merge
- 1つのノートブックは1人だけが編集する

  | ノートブック | 担当 | 内容 |
  |---|---|---|
  | `00_template.ipynb` | メンバーA | ひな形（各自コピーして使う） |
  | `01`・`02` | メンバーA | 架空の家計簿CSV、貯金・投資シミュレーション（作成済み・今回は変更なし） |
  | `03_spending_analysis.ipynb` | メンバーB | お金の使い方の分析（月ごとの収支、費目別の割合） |
  | `04_cpi_rates.ipynb` | メンバーB | e-Statの費目別CPIから物価上昇率を計算 |
  | `05_living_cost_forecast.ipynb` | メンバーC | 今・5年後・10年後の生活費の予測と棒グラフ、収支の折れ線グラフ、費目の円グラフ |

- ブランチ名は `メンバーの記号/内容`（例：`b/spending`、`c/living-cost`）
- `outputs/` のPNG名はノートブックの番号から始める（例：`03_monthly_balance.png`）
- ノートブック間のデータの受け渡しは CSV で行う。最初は `data/cpi_rates.csv`（04で作る → 05と02が読む）

### 2. README.md の更新
- セットアップの clone URL を `https://github.com/sakamotosan2525/kakeibo-inflation-app.git` にした
- 「分析と担当」の表にノートブック名と担当を追加、フォルダ構成を更新
- 「チームでの作業の流れ（git）」の節を追加：最初の1回（招待の承認 → clone → `.venv`）、毎回の流れ（`git switch main` → `git pull` → `git switch -c` → 作業 → 自分のファイルだけ `git add` → `git commit` → `git push -u origin` → Pull Request → merge）、main の更新を取り込む方法（`git merge main`）、VS Code の「ソース管理」画面での操作、衝突を防ぐルール
- 「データの受け渡し（CSV）」の節を追加し、`data/cpi_rates.csv` の仕様を**案**として記載（列：費目〔10大費目＋総合〕、低め、ふつう、高め〔年率。0.02＝年2%〕、UTF-8 BOM付き）。期間・出典・3パターンの決め方はメンバーBが04で決めて追記する

### 3. CLAUDE.md の更新
- 「分析と担当」にノートブック名を追記
- 「ルール」に git のルールを追加（ブランチで作業してPRで main にまとめる／main に直接 push しない／自分の担当のノートブックとPNGだけコミット／他人のノートブックは編集もコミットもしない／受け渡しは README の仕様のCSVで行う）。メンバーが Claude Code を使っても守られるように、「自分＝使っているメンバー。分からなければ確認する」と書いた

### 4. ひな形ノートブック（`notebooks/00_template.ipynb`）
- 内容：タイトル・担当のMarkdown、パラメータ（`NOTEBOOK_NO`、使う家計簿）、import（`matplotlib_fontja` を含む）、パスの定義（`PROJECT_ROOT`・`DATA_DIR`・`OUTPUT_DIR`）、家計簿CSVの読み込み関数 `load_kakeibo()`（`encoding="utf-8-sig"`、「月」の列を追加）、計算の関数とグラフの関数を書く場所、注意書き（`DISCLAIMER`）と出典（`SOURCE_NOTE`）、まとめ
- `save_fig()` は PNG 名が `NOTEBOOK_NO_` から始まっていないとエラーにする（名前の重なりを防ぐ）
- 書き方は `02` に合わせた（Markdown → コード、docstring、Figure を返して `outputs/` に保存）
- `.venv` で上から実行してエラーがないことを確認（家計簿 1,122件、2024-10〜2026-09 を読み込めた）。出力は消してコミット

### 5. その他
- `.github/pull_request_template.md`：PRを作ると自動で入るひな形（何をしたか／変更したファイル／チェック：自分の担当のファイルだけ・上から全部実行・PNG名が重ならない・出典と注意書き）
- `.gitignore` に `.DS_Store`（macOS）と `Thumbs.db`（Windows）を追加
- リポジトリに個人名を書かないことにし、README・CLAUDE.md・作業メモ（day3・day4）の名前を「メンバーA・B・C」に置き換えた（対応表はグループ内だけで共有。01・02のノートブックは今回は変更しないので後で直す）
- 今回だけ（チームが作業を始める前なので）`main` に直接 push
- GitHub CLI でメンバーB・メンバーCを Collaborator（push 権限）に招待する（GitHubユーザー名を確認してから）

## 発生した課題・原因・対応

| 課題 | 原因 | 対応 | 解決 |
|---|---|---|---|
| 同じノートブックを複数人で編集すると git で衝突しやすい | `.ipynb` は出力や実行回数も含むJSONで、差分が大きくなる | 1つのノートブックは1人だけが編集する。受け渡しはCSVにする | ○ |
| 他人のノートブックを試しに実行するだけで差分が出る | 実行すると出力・実行回数が書き換わる | `git restore <ファイル>` で戻す、`git add .` を使わないことを README・CLAUDE.md のルールにした | ○ |
| PNGの名前が重なると上書きされる | 全員が同じ `outputs/` に保存する | PNG名をノートブックの番号から始めるルールにし、ひな形の `save_fig()` でチェック | ○ |
| ノートブックの中身をコマンドで表示すると `UnicodeEncodeError: 'cp932'` | Windowsのコンソールの文字コード（cp932）で「⚠️」などを表示できない | `PYTHONIOENCODING=utf-8` を付けて実行 | ○ |

## 次にやること
- メンバーB・メンバーC：招待を承認 → clone → `.venv` → `00_template.ipynb` をコピーして各自のブランチで作業
- メンバーB：`04` で `data/cpi_rates.csv` を作り、期間・出典・3パターンの決め方を README に追記
- メンバーA：Pull Request を確認して merge。`cpi_rates.csv` ができたら `02` の `INFLATION_SCENARIOS` を「総合」の行に差し替える
