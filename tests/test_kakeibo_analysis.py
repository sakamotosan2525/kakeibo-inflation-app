"""家計簿の分析（app_pages/kakeibo_analysis.py）の画面のテスト。

実行：プロジェクトのルートで  pytest
"""

from test_pages import make_app

from src.constants import DATA_STUDENT

PAGE = "app_pages/kakeibo_analysis.py"


def share_table(at):
    """「費目別の支出割合」の表（画面の最初の表）を返す。"""
    return at.dataframe[0].value


def test_share_follows_period():
    """表示期間を変えると、費目別の支出割合もその期間だけで計算し直す。"""
    at = make_app(DATA_STUDENT)
    at.switch_page(PAGE).run()
    whole = share_table(at)

    at.select_slider[0].set_value(("2025-01", "2025-01")).run()
    assert not at.exception
    one_month = share_table(at)

    # 1か月分の支出の合計は、全期間より小さい
    assert one_month["支出の合計"].sum() < whole["支出の合計"].sum()
    # 1か月だけなので、月平均＝その月の合計
    assert (one_month["月平均"] == one_month["支出の合計"]).all()
    # 割合の合計は1（100%）
    assert abs(one_month["割合"].sum() - 1) < 1e-9
    # どの期間で計算したかを表示している
    assert any("2025-01〜2025-01 の支出で計算" in c.value for c in at.caption)
