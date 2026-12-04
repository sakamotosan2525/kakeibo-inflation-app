"""家族構成の変化（大人・子供・犬・猫）による生活費の試算（担当：メンバーD）。

関数：
- calculate_household_forecast：大人の人数・子供（ライフステージ別）・犬・猫が変わったときの
  費目別の月間生活費を試算する（予測ではなく、目安の金額を前提に置いた試算）
- plot_household_comparison：今と試算の費目別の月間支出を比べる棒グラフ
使う画面：app_pages/living_cost.py

関数の決まり（全員共通。CLAUDE.md にも同じことを書いている）
- 家計簿は「日付・区分・費目・金額・メモ」の列のDataFrameで受け取る
  （日付は日付型、金額は整数、支出もプラスの値。列名は src/constants.py の定数を使う）
- 計算の関数とグラフの関数を分ける。src/ の関数の中では st. を使わない
  （例外：データを取得する関数に付ける @st.cache_data と、Aの共通部分
   src/settings.py・src/state.py・src/ui.py）
- グラフの関数は matplotlib の Figure を返すだけにする（PNGの保存はしない）。
  日本語の表示は matplotlib_fontja（import matplotlib_fontja）を使う
- ファイルのパスは src/constants.py の定数（DATA_DIR、CACHE_DIR など）を使う
- 関数には日本語のdocstring、計算式には日本語のコメントを書く
- 他人のノートブックのコードはコピーしない（移すのはそのノートブックの担当者）
"""

import matplotlib.pyplot as plt
import matplotlib_fontja  # noqa: F401
import numpy as np
import pandas as pd
from matplotlib.figure import Figure

from src.constants import (
    COL_CATEGORY,
    INFLATION_PATTERN_DEFAULT,
    INFLATION_PATTERNS,
)

# 出典情報（画面表示・docstring用）
HOUSEHOLD_SOURCE_TEXT = (
    "総務省統計局「家計調査（家計収支編）」、"
    "文部科学省「令和5年度 子供の学習費調査」（令和8年1月16日訂正版）、"
    "国立成育医療研究センター「0歳～高校3年生の子育てにかかる年間費用の調査」（2025年10月公表）、"
    "一般社団法人ペットフード協会「令和7年（2025年）全国犬猫飼育実態調査」"
)

# 大人1人を 1.00 としたときの大人人数別（1〜4人）の費目別支出倍率（目安係数）
# ※ 総務省統計局「家計調査」の世帯人員別の支出の傾向を参考に設定した目安で、統計の数字そのものではない
# ※ 将来的に e-Stat API の世帯人員別統計データから算出した比率へ差し替え可能
DEFAULT_ADULT_MULTIPLIERS: dict[str, dict[int, float]] = {
    "食料": {1: 1.00, 2: 1.75, 3: 2.35, 4: 2.90},
    "住居": {1: 1.00, 2: 1.25, 3: 1.40, 4: 1.50},
    "光熱・水道": {1: 1.00, 2: 1.45, 3: 1.80, 4: 2.10},
    "家具・家事用品": {1: 1.00, 2: 1.60, 3: 2.05, 4: 2.45},
    "被服及び履物": {1: 1.00, 2: 1.70, 3: 2.30, 4: 2.85},
    "保健医療": {1: 1.00, 2: 1.80, 3: 2.40, 4: 2.95},
    "交通・通信": {1: 1.00, 2: 1.65, 3: 2.25, 4: 2.80},
    "教育": {1: 1.00, 2: 1.00, 3: 1.00, 4: 1.00},
    "教養娯楽": {1: 1.00, 2: 1.65, 3: 2.25, 4: 2.80},
    "諸雑費": {1: 1.00, 2: 1.70, 3: 2.30, 4: 2.85},
}

FALLBACK_ADULT_MULTIPLIER: dict[int, float] = {1: 1.00, 2: 1.65, 3: 2.25, 4: 2.80}

# 子どものライフステージ別・1人あたり月間増加額（円）
# ・教育（幼稚園〜高校）：文部科学省「令和5年度 子供の学習費調査」の公表年額を12で割った実数（丸めなし）
# ・教育以外の生活費増分：国立成育医療研究センター「0歳～高校3年生の子育てにかかる年間費用の調査」（2025年10月公表）等を参考にした目安
CHILD_STAGE_MONTHLY_COSTS: dict[str, dict[str, float]] = {
    "赤ちゃん期（0〜2歳）": {
        "食料": 8000,
        "光熱・水道": 2000,
        "家具・家事用品": 4000,
        "被服及び履物": 4000,
        "保健医療": 1500,
        "教養娯楽": 3000,
        "諸雑費": 12000,  # おむつ・ベビー用品等
    },
    "幼稚園・保育園（公立）": {
        "食料": 10000,
        "光熱・水道": 2000,
        "被服及び履物": 4000,
        "保健医療": 1500,
        "教育": 184646 / 12,  # 公表年額 184,646円（月約15,387.17円）
        "教養娯楽": 5000,
        "諸雑費": 4000,
    },
    "幼稚園・保育園（私立）": {
        "食料": 10000,
        "光熱・水道": 2000,
        "被服及び履物": 4000,
        "保健医療": 1500,
        "教育": 347338 / 12,  # 公表年額 347,338円（月約28,944.83円）
        "教養娯楽": 5000,
        "諸雑費": 4000,
    },
    "小学校（公立）": {
        "食料": 15000,
        "光熱・水道": 2500,
        "被服及び履物": 5000,
        "保健医療": 1500,
        "交通・通信": 1500,
        "教育": 366599 / 12,  # 公表年額 366,599円（月約30,549.92円）
        "教養娯楽": 7000,
        "諸雑費": 4000,
    },
    "小学校（私立）": {
        "食料": 15000,
        "光熱・水道": 2500,
        "被服及び履物": 6000,
        "保健医療": 1500,
        "交通・通信": 4000,
        "教育": 1741516 / 12,  # 公表年額 1,741,516円（月約145,126.33円）
        "教養娯楽": 8000,
        "諸雑費": 5000,
    },
    "中学校（公立）": {
        "食料": 22000,
        "光熱・水道": 3000,
        "被服及び履物": 6000,
        "保健医療": 1500,
        "交通・通信": 4000,
        "教育": 542450 / 12,  # 公表年額 542,450円（月約45,204.17円）
        "教養娯楽": 8000,
        "諸雑費": 6000,
    },
    "中学校（私立）": {
        "食料": 22000,
        "光熱・水道": 3000,
        "被服及び履物": 7000,
        "保健医療": 1500,
        "交通・通信": 6000,
        "教育": 1560359 / 12,  # 公表年額 1,560,359円（月約130,029.92円）
        "教養娯楽": 9000,
        "諸雑費": 7000,
    },
    "高校（公立）": {
        "食料": 25000,
        "光熱・水道": 3500,
        "被服及び履物": 7000,
        "保健医療": 1500,
        "交通・通信": 6000,
        "教育": 596954 / 12,  # 公表年額 596,954円（月約49,746.17円）
        "教養娯楽": 10000,
        "諸雑費": 8000,
    },
    "高校（私立）": {
        "食料": 25000,
        "光熱・水道": 3500,
        "被服及び履物": 8000,
        "保健医療": 1500,
        "交通・通信": 7000,
        "教育": 1179261 / 12,  # 公表年額 1,179,261円（月98,271.75円）
        "教養娯楽": 10000,
        "諸雑費": 9000,
    },
    "大学（国公立・自宅通学目安）": {
        "食料": 25000,
        "光熱・水道": 3500,
        "被服及び履物": 7000,
        "交通・通信": 8000,
        "教育": 55000,  # ※大学は学習費調査の対象外のため授業料等の目安値
        "教養娯楽": 10000,
        "諸雑費": 8000,
    },
    "大学（私立・自宅通学目安）": {
        "食料": 25000,
        "光熱・水道": 3500,
        "被服及び履物": 7000,
        "交通・通信": 8000,
        "教育": 95000,  # ※大学は学習費調査の対象外のため授業料等の目安値
        "教養娯楽": 10000,
        "諸雑費": 8000,
    },
}

# ペット1頭あたりの月間増加額（円）
# 出典：一般社団法人ペットフード協会「令和7年（2025年）全国犬猫飼育実態調査」
# ・食料：同調査の1か月あたりフード・おやつ代公表実数（犬 4,646円・猫 4,517円）
# ・その他5費目：同調査の1か月あたり支出総額（犬 16,030円・猫 9,998円）からフード代を除いた残額を各費目へ配分
# ・光熱・水道：エアコン等による追加光熱費の目安（調査対象外のため別枠加算）
PET_MONTHLY_COSTS: dict[str, dict[str, int]] = {
    "dog": {
        "食料": 4646,          # フード・おやつ（公表実数）
        "光熱・水道": 1500,     # 冷暖房・洗濯等の追加光熱費目安
        "家具・家事用品": 1500,  # ケージ・ベッド・食器・消臭掃除用品等
        "保健医療": 4500,       # ワクチン・フィラリア予防薬・診察等
        "教養娯楽": 2884,       # トリミング・おもちゃ等
        "諸雑費": 2500,         # ペットシーツ・ペット保険等
    },
    "cat": {
        "食料": 4517,          # フード・おやつ（公表実数）
        "光熱・水道": 1000,     # 冷暖房等の追加光熱費目安
        "家具・家事用品": 1000,  # キャットタワー・爪とぎ・トイレ本体等
        "保健医療": 2500,       # ワクチン・診察等
        "教養娯楽": 481,        # おもちゃ等
        "諸雑費": 1500,         # 猫砂・ペット保険等
    },
}


def get_adult_multipliers() -> dict[str, dict[int, float]]:
    """大人人数別の費目別支出倍率を返す。

    総務省統計局「家計調査（家計収支編）」の世帯人員別の支出の傾向を参考に設定した目安の係数
    （統計の数字そのものではない）。
    将来的に e-Stat API から取得した実データ比率へ置き換えるための窓口関数。
    """
    return DEFAULT_ADULT_MULTIPLIERS


def get_child_stage_options() -> list[str]:
    """選択可能な子どものライフステージ一覧を返す。"""
    return list(CHILD_STAGE_MONTHLY_COSTS.keys())


def calculate_household_forecast(
    current_monthly: pd.Series,
    current_adults: int,
    target_adults: int,
    child_stages: list[str],
    dog_count: int,
    cat_count: int,
    years_ahead: int,
    annual_inflation_rate: float = INFLATION_PATTERNS[INFLATION_PATTERN_DEFAULT],
) -> tuple[pd.DataFrame, str]:
    """大人人数・子ども（ライフステージ別）・犬・猫の変化を踏まえた将来の月間支出を試算する。

    将来を予測するものではなく、目安の金額と物価上昇率を前提に置いた試算。

    出典：
    - 総務省統計局「家計調査（家計収支編）」
    - 文部科学省「令和5年度 子供の学習費調査」（令和8年1月16日訂正版）
    - 国立成育医療研究センター「0歳～高校3年生の子育てにかかる年間費用の調査」（2025年10月公表）
    - 一般社団法人ペットフード協会「令和7年（2025年）全国犬猫飼育実態調査」

    Args:
        current_monthly: 現在の費目別月間平均支出（indexが費目名のSeries）
        current_adults: 現在の大人人数（1〜4）
        target_adults: 将来の大人人数（1〜4）
        child_stages: 将来増える子ども一人ひとりのライフステージ名のリスト
        dog_count: 将来増える犬の頭数（0以上）
        cat_count: 将来増える猫の頭数（0以上）
        years_ahead: 何年後の試算か（0以上の整数）
        annual_inflation_rate: 年間の物価上昇率

    Returns:
        (試算結果のDataFrame, 試算の列の列名)
    """
    multipliers = get_adult_multipliers()

    # 経過年数による物価上昇倍率（複利計算）
    inflation_factor = (1.0 + annual_inflation_rate) ** years_ahead

    curr_key = min(max(current_adults, 1), 4)
    targ_key = min(max(target_adults, 1), 4)

    future_col = f"{years_ahead}年後の試算"
    rows = []

    for category, curr_amount in current_monthly.items():
        cat_name = str(category)
        cat_mult = multipliers.get(cat_name, FALLBACK_ADULT_MULTIPLIER)

        # 1. 大人の人数変化による基礎生活費の計算
        adult_ratio = cat_mult[targ_key] / cat_mult[curr_key]
        adult_base_amount = float(curr_amount) * adult_ratio

        # 2. 子どものライフステージ別月額の合計
        child_addon = float(
            sum(
                CHILD_STAGE_MONTHLY_COSTS.get(stage, {}).get(cat_name, 0.0)
                for stage in child_stages
            )
        )

        # 3. 犬・猫の頭数別月額の合計
        pet_addon = float(
            PET_MONTHLY_COSTS["dog"].get(cat_name, 0) * max(dog_count, 0)
            + PET_MONTHLY_COSTS["cat"].get(cat_name, 0) * max(cat_count, 0)
        )

        # 4. 合計に対して経過年数分の物価上昇率を反映
        predicted_amount = (adult_base_amount + child_addon + pet_addon) * inflation_factor
        diff_amount = predicted_amount - float(curr_amount)

        if curr_amount == 0:
            pct_change = 0.0 if predicted_amount == 0 else np.nan
        else:
            pct_change = (diff_amount / float(curr_amount)) * 100.0

        rows.append({
            COL_CATEGORY: cat_name,
            "現在（1か月平均）": float(curr_amount),
            "大人変化後ベース": adult_base_amount,
            "子供増分": child_addon,
            "ペット増分": pet_addon,
            future_col: predicted_amount,
            "増減額": diff_amount,
            "増減率": pct_change,
        })

    result_df = pd.DataFrame(rows)
    return result_df, future_col


def plot_household_comparison(forecast_df: pd.DataFrame, future_col: str) -> Figure:
    """現在と試算の費目別月間支出を並べた比較棒グラフ（Figure）を作成する。

    将来の棒グラフは「大人ベース」「子供増分」「ペット増分」の3段積み上げで描画する。
    """
    fig, ax = plt.subplots(figsize=(10, 5))

    categories = forecast_df[COL_CATEGORY].tolist()
    current_vals = forecast_df["現在（1か月平均）"].to_numpy()
    future_total = forecast_df[future_col].to_numpy()

    # 物価上昇率反映後の各内訳（大人ベース・子供増分・ペット増分）を比例配分で算出
    raw_sum = (
        forecast_df["大人変化後ベース"]
        + forecast_df["子供増分"]
        + forecast_df["ペット増分"]
    )
    inflation_ratio = np.where(raw_sum > 0, future_total / raw_sum, 0.0)
    future_adult_part = forecast_df["大人変化後ベース"].to_numpy() * inflation_ratio
    future_child_part = forecast_df["子供増分"].to_numpy() * inflation_ratio
    future_pet_part = forecast_df["ペット増分"].to_numpy() * inflation_ratio

    x = np.arange(len(categories))
    width = 0.38

    # 左側：現在の支出
    ax.bar(x - width / 2, current_vals, width, label="現在", color="#6c8ebf")

    # 右側：将来の支出（大人ベース → 子供増分 → ペット増分の3段積み上げ）
    ax.bar(
        x + width / 2,
        future_adult_part,
        width,
        label=f"{future_col}（大人ベース）",
        color="#e07a5f",
    )
    ax.bar(
        x + width / 2,
        future_child_part,
        width,
        bottom=future_adult_part,
        label=f"{future_col}（子供増分）",
        color="#f2cc8f",
    )
    ax.bar(
        x + width / 2,
        future_pet_part,
        width,
        bottom=future_adult_part + future_child_part,
        label=f"{future_col}（ペット増分）",
        color="#81b29a",
    )

    ax.set_title("家族構成の変化による費目別月間支出の比較")
    ax.set_ylabel("月間支出（円）")
    ax.set_xticks(x)
    ax.set_xticklabels(categories, rotation=30, ha="right")
    ax.grid(axis="y", linestyle="--", alpha=0.5)
    ax.legend()

    fig.tight_layout()
    plt.close(fig)
    return fig