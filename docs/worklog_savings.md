# 作業記録：貯金・投資の試算（メンバーA）

- 日付：2026-11-20
- ブランチ：`feature/a-savings`
- 目的：ノートブック02の関数を `src/savings.py` に移し（ほかのメンバーが関数を移すときの見本にする）、「貯金・投資の試算」の画面を作る

## 作ったもの

| ファイル | 内容 |
|---|---|
| `src/savings.py` | ノートブック02から移した関数。取得：`load_price_data`（保存済みのCSVを30日使い、過ぎたら取り直す。取れなければ古いCSV。状態を戻り値で返す）、`load_market_data`（`@st.cache_data`、ACWI とドル円を円換算の月次データにする）。計算：`to_monthly_jpy`、`calc_cagr`、`cagr_table`、`monthly_rate`、`simulate_savings`、`to_real_value`、`build_simulation`、`backtest_dca`、`below_principal_periods`。新しく作った関数：`invest_rate_options`、`resolve_invest_rate`、`summarize_simulation`（ホームでも使う）、`summarize_backtest`。グラフ：`plot_simulation`、`plot_backtest`（Figure を返すだけ） |
| `app_pages/savings.py` | 入力（積立額・期間・預金金利・投資の年率・物価上昇率のパターン）、結果の st.metric（枠付き。貯金・投資の金額と実質の価値に元本との差を delta で表示し、プラスは緑・マイナスは赤。実質の価値の下に「元本より増える／目減りする」の色付きバッジ）、推移のグラフ、折りたたみ2つ（年率の内訳、過去の実際の値動きで積み立てた場合）、注意書き・試算の前提・出典 |
| `src/state.py` | 試算の条件6つの保存用キーとウィジェット用キー、`bind_widget`（サイドバーと同じ方式を画面の入力欄でも1行で使えるようにした）、`get_savings_conditions`（ホームから読む用） |
| `src/constants.py` | 物価上昇率のパターン `INFLATION_PATTERNS`（低め1%・ふつう2%・高め3%、B の `src/cpi.py` ができるまでの仮の値）、`INFLATION_PATTERN_DEFAULT` |
| `CLAUDE.md` | 「データの前提」に、物価上昇率の仮の値の場所を足した |
| `tests/test_savings.py` | 計算の関数、データの取得（4通りの状態）、画面（通常・古いデータ・データなし・画面を移っても値が残る・手入力の欄）のテスト 19件 |

ノートブックから移さなかったもの：`save_fig`、`plot_price_and_dividend`、`plot_scenarios`、`average_monthly_surplus`、`get_currency`（ACWI はドル建てとして定数にした）。図の中の注意書き（`add_footer`）は、画面に出すのでやめた。

## 確認したこと
- `pytest`：47件すべて成功（既存の28件＋新しい19件）
- `streamlit run main.py` でブラウザ（Chrome）で確認
  - 試算の画面が表示され、投資の年率の選択肢が「全期間（2008年3月〜）年11.1%」「直近10年（2016年10月〜）年17.2%」「直近5年（2021年10月〜）年17.6%」「自分で入力」と出る
  - 積立額を1,000円増やす、物価上昇率を「高め」にすると、元本 2,400,000円 → 2,640,000円 など結果が変わる
  - 「使い方・出典」に移って戻っても、積立額と「高め」が残っている
  - サンプル：大学生／サンプル：社会人／自分のデータ に切り替えても、エラーなく表示される（家計簿がなくても使える画面）
  - 注意書き・試算の前提・出典が出る。コンソールにエラーなし
- 取得のし直し：`data/cache/` に保存してあったCSVは 2026-10-16 のもの（30日を過ぎていた）なので、最初に開いたときに取り直して保存し直した。`data/cache/` の名前を一時的に変えて動かすと、フォルダを作って取得・保存した（2026-11-19 までのデータ）。確かめたあと元に戻した
- グラフを画像にして見た目を確認（日本語が出る、実線＝金額・破線＝実質の価値・点線＝元本、元本割れの時期が赤）
- 例外対応はテストで確認：取得できず古いCSVを使うと st.warning（「2026年10月 時点」）、どちらもないと st.error と手入力の欄だけになり、試算は出る。折りたたみは st.info

- レビューの指摘（投資のプラス・マイナスの数字を目立たせる）に合わせ、金額の metric にも元本との差を付け、元本に対する割合（%）と色付きのバッジを足した

## つまずいたこと
- **画面の入力欄でも値が消えないようにする**：サイドバーと同じく保存用とウィジェット用のキーを分けたが、入力欄が6つあるので、毎回「保存した値をウィジェットへ戻す・on_change を付ける」を書くと長くなる。`bind_widget(保存用のキー, ウィジェット用のキー)` が `key`・`on_change`・`args` を返すようにし、`**bind_widget(...)` で渡すようにした。radio の選択肢が減ったとき（データが短い・取れない）に保存した値が選択肢にないとエラーになるので、そのときは最初の選択肢に戻す
- **src では st. を使えない**：ノートブックでは print で「キャッシュを読み込みました」と出していたが、`load_price_data` は状態（取得した／保存済み／古い／ない）を戻り値で返し、表示は画面で行うようにした
- **テストでネットにつながない**：yfinance で取る部分だけを `_fetch_from_yahoo` に分け、テストではこれと `CACHE_DIR` を monkeypatch で差し替えた。`load_market_data` は `@st.cache_data` で結果を覚えるので、テストの前後で `st.cache_data.clear()` を呼ぶ
- **月の表示**：「2008年3月」のように0を付けずに書くための `%#m` は Windows だけの書き方（Community Cloud の Linux では `%-m`）なので、`start.month` を使った
- ブラウザの確認中、Chrome のスクリーンショットがタイムアウトしたので、ページの文字の読み取りで確認し、グラフは画像に書き出して確認した

## 残った課題
- 物価上昇率を B の `src/cpi.py` の値に差し替える（`app_pages/savings.py` と `src/constants.py` に TODO）。「自分の物価上昇率」のパターンを足すかも B と決める
- ホームに試算の結果を出す（`get_savings_conditions` と `summarize_simulation` を使う）
- Community Cloud では `data/cache/` が git に入っていないので、最初に開いた人のときに取得する。取れないときは手入力だけになる（公開後に動きを確認する）
- 次の作業：家計簿の入力と、CSVでの保存・読み込み（`feature/a-input`）
