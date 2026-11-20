"""全画面が例外なく動くかの確認（ひな形。以後はメンバーDが書き足す）。

実行：プロジェクトのルートで  pytest

■ テストの書き方（streamlit.testing.v1.AppTest）
ブラウザを開かずに、アプリを Python の中で動かして結果を調べられる。

    at = AppTest.from_file(str(MAIN_PATH), default_timeout=30)  # main.py を読み込む
    at.run()                                         # 1回動かす（最初はホーム画面）
    at.selectbox(key=WIDGET_DATA_CHOICE).select("自分のデータ").run()  # サイドバーのデータを切り替える
    at.switch_page("app_pages/living_cost.py").run()     # 画面を切り替えて動かす
    assert not at.exception                          # 例外（エラー）が出ていない
    assert at.title[0].value == "将来の生活費"         # タイトルが出ている
    assert "先に家計簿を" in at.info[0].value          # st.info の文章を調べる

- 画面の部品は at.title、at.info、at.warning、at.metric、at.dataframe などで取り出せる（表示された順のリスト）
- 入力欄は at.number_input(key="...").set_value(1000).run() のように操作できる
  （key を付けた部品は key で探せるので、画面を作るときに key を付けておくとテストしやすい）
- session_state は at.session_state["キー"] で読み書きできる
- 例外対応のテスト（例：データがないとき、変な値を入れたとき）は、下の test_* のように
  「状態を作る → 画面を動かす → 表示を調べる」の順に書き足していく
"""

import pytest
from streamlit.testing.v1 import AppTest

from src.constants import DATA_CHOICES, DATA_STUDENT, DATA_USER, DATA_WORKER, ROOT_DIR
from src.state import (
    KEY_DATA_CHOICE,
    KEY_TARGET_MONTH,
    WIDGET_DATA_CHOICE,
    WIDGET_TARGET_MONTH,
)

MAIN_PATH = ROOT_DIR / "main.py"

# 画面のファイル → タイトル（main.py の st.navigation と同じ順）
PAGES = {
    "app_pages/home.py": "ホーム（今月のまとめ）",
    "app_pages/kakeibo_input.py": "家計簿の入力",
    "app_pages/kakeibo_analysis.py": "家計簿の分析",
    "app_pages/my_inflation.py": "自分の物価上昇率",
    "app_pages/living_cost.py": "将来の生活費",
    "app_pages/savings.py": "貯金・投資の試算",
    "app_pages/guide.py": "使い方・出典",
}

# 家計簿のデータを使う画面（データがないと案内を出して止まる）
PAGES_NEED_KAKEIBO = [
    "app_pages/home.py",
    "app_pages/kakeibo_analysis.py",
    "app_pages/my_inflation.py",
    "app_pages/living_cost.py",
]


def make_app(data_choice: str) -> AppTest:
    """main.py を動かし、サイドバーの「使うデータ」を選んだ状態の AppTest を返す。"""
    at = AppTest.from_file(str(MAIN_PATH), default_timeout=30)
    at.run()
    at.selectbox(key=WIDGET_DATA_CHOICE).select(data_choice).run()
    return at


@pytest.mark.parametrize("data_choice", DATA_CHOICES)
@pytest.mark.parametrize("page", list(PAGES))
def test_page_runs_without_exception(page, data_choice):
    """7つの画面 × 3通りのデータで、例外が出ずにタイトルが表示される。"""
    at = make_app(data_choice)
    at.switch_page(page).run()
    assert not at.exception, f"{page}（{data_choice}）で例外：{at.exception}"
    assert at.title[0].value == PAGES[page]


@pytest.mark.parametrize("page", PAGES_NEED_KAKEIBO)
def test_no_kakeibo_shows_guide(page):
    """自分のデータが未入力のとき、家計簿を使う画面は案内（st.info）を出して止まる。"""
    at = make_app(DATA_USER)
    at.switch_page(page).run()
    assert not at.exception
    assert "先に家計簿を入力するか" in at.info[0].value


def test_target_month_defaults_to_latest():
    """サンプルを選ぶと、対象の月の初期値はデータの最新の月になる。"""
    at = make_app(DATA_STUDENT)
    assert at.session_state[KEY_TARGET_MONTH] == "2026-09"


def test_target_month_is_none_without_data():
    """自分のデータが未入力のとき、対象の月は None になる。"""
    at = make_app(DATA_USER)
    assert at.session_state[KEY_TARGET_MONTH] is None


def test_sidebar_choice_kept_after_page_switch():
    """サイドバーで選んだデータと月は、画面を切り替えても変わらない。"""
    at = make_app(DATA_WORKER)
    at.selectbox(key=WIDGET_TARGET_MONTH).select("2025-04").run()
    at.switch_page("app_pages/guide.py").run()
    at.switch_page("app_pages/home.py").run()
    assert not at.exception
    assert at.session_state[KEY_DATA_CHOICE] == DATA_WORKER
    assert at.session_state[KEY_TARGET_MONTH] == "2025-04"
    assert at.expander[0].label.startswith("2025-04 の明細")
