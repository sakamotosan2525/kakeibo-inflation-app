# 作業記録：Streamlitアプリの土台づくり（メンバーA）

- 日付：2026-11-19
- ブランチ：`setup/app-base`
- 目的：メンバーB・C・Dがそれぞれの画面を並行して作り始められる状態にする

## 今回から変わった前提
- データ分析（ノートブック）の段階から、Streamlit でアプリを作る段階に移った
- git：main で直接作業するルールをやめ、ブランチ → Pull Request → リーダー（A）が merge する流れにした
- アプリのコード（`main.py`、`app_pages/`、`src/`、`tests/`）は `.py`。ノートブックは `.ipynb` のまま残す
- リポジトリは public にする予定なので、実名・APIキー・本物の家計簿データを書かない（メンバーは A〜D の記号）
- 家計簿はサーバーに保存しない（`st.session_state` に置き、CSVのダウンロード・アップロードで受け渡す）
- メンバーDが参加

## 作ったもの

| ファイル | 内容 |
|---|---|
| `main.py` | 入口。`st.navigation` で7画面を切り替え、共通のサイドバー（使うデータ、対象の月、架空のデータの表示、未ダウンロードの警告）を出す |
| `app_pages/home.py` | ホーム。今は動作確認用に、データの名前・期間・件数と対象の月の明細だけを表示 |
| `app_pages/` のほかの6画面 | タイトルと「準備中（担当：メンバーX）」、作る内容の一覧。将来の生活費・貯金と投資の試算は注意書きも表示 |
| `src/constants.py` | ルートのパス（`Path(__file__)` から求める）、家計簿の列、区分、10大費目、データの選択肢、注意書き |
| `src/settings.py` | `get_secret(name)`：st.secrets → 環境変数 → 空文字 |
| `src/data_io.py` | `load_sample`、`normalize_kakeibo`、`to_csv_bytes`。`read_kakeibo_csv` は枠だけ（次の作業） |
| `src/state.py` | session_state のキーの定数と、`init_state`・`get_kakeibo`・`set_user_kakeibo`・`mark_downloaded`・`get_target_month` など |
| `src/ui.py` | `require_kakeibo`、`show_placeholder`、`show_disclaimer` |
| `src/` の担当別ファイル（8つ） | docstringに担当、移す元のノートブック、移す予定の関数、関数の決まりを書いた枠 |
| `tests/test_pages.py`・`tests/conftest.py`・`pytest.ini` | 7画面 × 3通りのデータで例外が出ないかなどの確認（28件） |
| `.streamlit/secrets.toml.example` | `ESTAT_APP_ID = ""` と使い方 |
| `requirements.txt` | streamlit、requests、pytest を追加（バージョンは固定しない） |
| `.gitignore` | `data/user/`、`.pytest_cache/` を追加 |
| `CLAUDE.md`・`README.md`・`.github/pull_request_template.md` | アプリの段階の前提・担当・gitの流れ・公開の手順に書き直した |

## 確認したこと
- `pip install -r requirements.txt` が通った（streamlit 1.67.0 / requests 2.34.2 / pytest 9.2.0、Python 3.12）
- `pytest`：28件すべて成功
  - 7画面 × 3通りのデータ（サンプル：大学生／サンプル：社会人／自分のデータ（未入力））で例外が出ず、タイトルが出る
  - 自分のデータが未入力のとき、家計簿を使う4画面は案内（st.info）を出して止まる
  - 対象の月の初期値は最新の月（2026-09）、データがないときは None
  - サイドバーで選んだデータと月は、画面を切り替えても変わらない
- リポジトリの外のフォルダから `pytest` を実行しても通った（データのパスは `Path(__file__)` から求めているため）
- 1つ上のフォルダから `streamlit run syakaikouki-2026/main.py` で起動でき、エラーが出なかった
- ブラウザ（Chrome）で確認：日本語のメニューが設計の順に並ぶ、サイドバーの表示、データ・月の切り替え、画面を移っても選択が保たれる、自分のデータ（未入力）で案内とリンクが出る、コンソールにエラーなし。`app_pages/` に変えたあとも、新しく起動したサーバーで日本語のメニューが出た（起動直後の数秒は画面を撮れなかったが、Streamlit が古い方式に入るのは `pages/` フォルダがあるときだけなので、原因はなくなった）

## つまずいたこと
- **画面を切り替えるとサイドバーの選択が消える**：ウィジェットに直結した session_state のキーは、画面を切り替えると消えることがある。保存用のキー（`data_choice` など）とウィジェット用のキー（`_widget_data_choice` など）を分け、`on_change` で保存用のキーへ写すようにした
- **`pages/` フォルダの自動判定**：Streamlit は main.py の隣に `pages/` という名前のフォルダがあると、古い方式の複数画面だと判定する。AppTest では2回目以降に main.py が飛ばされてサイドバーが消え、ブラウザでもサーバー起動直後の最初の1回だけ、メニューが英語名（main, guide, home…）で数秒出た。最初はテスト側で判定を解除して回避したが、ブラウザでの確認のあと、フォルダ名を `app_pages/` に変えて根本から直した（テスト側の回避策は削除）

## 残った課題
- 家計簿の入力画面の中身、`read_kakeibo_csv` の中身（次の作業：データの保存・読み込み、A）
- `src/savings.py` への移植と貯金・投資の試算の画面（次の作業、A）
- ホームの本番の内容（各画面の関数ができてから、A）
- B・C・D の担当の画面と関数
- `data/cpi_rates.csv` の仕様（README）の確定と、アプリでの物価上昇率の受け渡し方法（`src/cpi.py` の関数の戻り値にするか）をBと決める
