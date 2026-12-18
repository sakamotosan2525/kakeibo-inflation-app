"""家族構成の変化（大人・子供・犬・猫）による生活費の試算（担当：メンバーD）。

関数：
- calculate_household_forecast：大人の人数・子供（ライフステージ別）・犬・猫が変わったときの
  費目別の月間生活費を試算する（予測ではなく、目安の金額を前提に置いた試算）
- plot_household_comparison：今と試算の費目別の月間支出を比べる棒グラフ（Altair。改修⑨でAが matplotlib から直した）
- load_adult_multipliers：大人の人数による支出の倍率を、e-Stat の家計調査（世帯人員別）から読み込む
  （取れないときは予備の目安係数 DEFAULT_ADULT_MULTIPLIERS）
使う画面：app_pages/living_cost.py

関数の決まり（全員共通。CLAUDE.md にも同じことを書いている）
- 家計簿は「日付・区分・費目・金額・メモ」の列のDataFrameで受け取る
  （日付は日付型、金額は整数、支出もプラスの値。列名は src/constants.py の定数を使う）
- 計算の関数とグラフの関数を分ける。src/ の関数の中では st. を使わない
  （例外：データを取得する関数に付ける @st.cache_data と、Aの共通部分
   src/settings.py・src/state.py・src/ui.py）
- グラフの関数は Altair のグラフ（alt.Chart など）を返すだけにする。
  画面では st.altair_chart(..., width="stretch") で出す。色・字の大きさ・数字の書き方は src/chart_style.py を使う
- ファイルのパスは src/constants.py の定数（DATA_DIR、CACHE_DIR など）を使う
- 関数には日本語のdocstring、計算式には日本語のコメントを書く
- 他人のノートブックのコードはコピーしない（移すのはそのノートブックの担当者）
"""

import json
import re
import time
from pathlib import Path

import altair as alt
import numpy as np
import pandas as pd
import requests
import streamlit as st

from src.chart_style import CATEGORY_COLORS, FORMAT_YEN, style_chart, yen_title
from src.constants import (
    CACHE_DIR,
    COL_CATEGORY,
    CPI_CATEGORIES,
    INFLATION_PATTERN_DEFAULT,
    INFLATION_PATTERNS,
)
from src.settings import ESTAT_APP_ID, get_secret

# e-Stat API のベースURLと、総務省「家計調査（家計収支編・用途分類・全国）」の統計表ID
ESTAT_BASE_URL = "https://api.e-stat.go.jp/rest/3.0/app/json"
SINGLE_HOUSEHOLD_STATS_ID = "0003000797"  # 家計調査 家計収支編 単身世帯 用途分類（総数）全国（1人世帯）
MULTI_HOUSEHOLD_STATS_ID = "0002070009"   # 家計調査 家計収支編 二人以上の世帯 用途分類（世帯人員別：2〜4人）

HOUSEHOLD_CACHE_FILE = CACHE_DIR / "household_adult_multipliers.json"
HOUSEHOLD_CACHE_MAX_AGE_DAYS = 30

# e-Stat 取得状態（app_pages/living_cost.py での表示切り替え用）
HOUSEHOLD_STATUS_FETCHED = "fetched"  # e-Stat API から新規取得した
HOUSEHOLD_STATUS_CACHED = "cached"    # キャッシュ済みの e-Stat データを使った
HOUSEHOLD_STATUS_NO_KEY = "no_key"    # APIキー未設定のため予備の目安係数を使った
HOUSEHOLD_STATUS_FAILED = "failed"    # 取得できなかったため予備の目安係数を使った

# 出典情報（画面表示・docstring用）
HOUSEHOLD_SOURCE_TEXT = (
    "総務省統計局「家計調査（家計収支編）」（e-Stat API より取得）、"
    "文部科学省「令和5年度 子供の学習費調査」（令和8年1月16日訂正版）、"
    "国立成育医療研究センター「0歳～高校3年生の子育てにかかる年間費用の調査」（2025年10月公表）、"
    "一般社団法人ペットフード協会「令和7年（2025年）全国犬猫飼育実態調査」"
)

# 大人1人を 1.00 としたときの大人人数別（1〜4人）の費目別支出倍率（予備の目安係数）
# 総務省統計局「家計調査」の世帯人員別の支出の傾向を参考に設定した目安で、統計の数字そのものではない
# e-Stat API が使えない場合のフォールバック、および1人世帯の支出が0円の費目の補完に使用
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


# =====================================================================
# e-Stat API（家計調査・世帯人員別支出）の取得と倍率計算
# =====================================================================

def _as_list(value) -> list:
    """e-Stat API の応答値をリスト形式に統一する。"""
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def _normalize_label(label: str) -> str:
    """分類名の先頭番号や空白を取り除いて正規化する（例：'01 食料' -> '食料'）。"""
    cleaned = re.sub(r"^[\d０-９\.\-\s ]+", "", str(label))
    return re.sub(r"[\s ]+", "", cleaned)


def _inspect_kakei_meta(
    app_id: str,
    stats_data_id: str,
    household_type_keyword: str,
    require_person_axis: bool,
) -> dict:
    """家計調査（用途分類）のメタ情報から、10大費目・世帯区分・世帯人員・年次コードを取得する。"""
    response = requests.get(
        f"{ESTAT_BASE_URL}/getMetaInfo",
        params={"appId": app_id, "statsDataId": stats_data_id, "lang": "J"},
        timeout=30,
    )
    response.raise_for_status()
    result = response.json().get("GET_META_INFO", {})
    if str(result.get("RESULT", {}).get("STATUS")) != "0":
        raise RuntimeError(
            f"e-Stat メタ情報取得エラー({stats_data_id}): {result.get('RESULT', {}).get('ERROR_MSG', '')}"
        )

    class_objs = _as_list(
        result.get("METADATA_INF", {}).get("CLASS_INF", {}).get("CLASS_OBJ")
    )

    tab_code: str | None = None
    area_code: str | None = None
    cat01_codes: dict[str, str] = {}
    cat02_code: str | None = None
    person_codes: dict[int, str] = {}
    year_to_time: dict[str, str] = {}

    for obj in class_objs:
        axis_id = str(obj.get("@id", ""))
        classes = _as_list(obj.get("CLASS"))
        if not classes:
            continue

        if axis_id == "tab":
            # 表章項目（「金額」または単位が「円」の項目を選択）
            for cls in classes:
                if "金額" in str(cls.get("@name", "")) or str(cls.get("@unit", "")) == "円":
                    tab_code = str(cls.get("@code", ""))
                    break
            if tab_code is None:
                tab_code = str(classes[0].get("@code", ""))

        elif axis_id == "area":
            # 地域区分（「全国」を選択）
            for cls in classes:
                if str(cls.get("@code", "")) == "00000" or "全国" in str(cls.get("@name", "")):
                    area_code = str(cls.get("@code", ""))
                    break
            if area_code is None:
                area_code = str(classes[0].get("@code", ""))

        elif axis_id == "cat01":
            # 用途分類から10大費目（大分類の浅い階層を優先）を抽出
            matched: dict[str, tuple[int, str]] = {}
            for cls in classes:
                norm_name = _normalize_label(cls.get("@name", ""))
                if norm_name in CPI_CATEGORIES:
                    level = int(cls.get("@level", 99)) if str(cls.get("@level", "")).isdigit() else 99
                    code = str(cls.get("@code", ""))
                    if norm_name not in matched or level < matched[norm_name][0]:
                        matched[norm_name] = (level, code)
            cat01_codes = {cat: info[1] for cat, info in matched.items()}

        elif axis_id == "cat02":
            # 世帯区分（単身世帯 / 二人以上の世帯（2000年～）など）を選択
            for cls in classes:
                c_name = str(cls.get("@name", ""))
                if household_type_keyword in c_name:
                    cat02_code = str(cls.get("@code", ""))
                    break
            if cat02_code is None:
                cat02_code = str(classes[0].get("@code", ""))

        elif axis_id == "cat03" and require_person_axis:
            # 世帯人員（2人・3人・4人）のコードを取得（先頭の数字を消さないよう空白除去のみ行う）
            for cls in classes:
                clean_name = re.sub(r"[\s ]+", "", str(cls.get("@name", "")))
                if clean_name == "2人":
                    person_codes[2] = str(cls.get("@code", ""))
                elif clean_name == "3人":
                    person_codes[3] = str(cls.get("@code", ""))
                elif clean_name in ("4人", "4人以上"):
                    person_codes[4] = str(cls.get("@code", ""))

        elif axis_id == "time":
            # 年次コード（例：'2024年' -> code）を収集
            for cls in classes:
                t_name = str(cls.get("@name", "")).strip()
                t_code = str(cls.get("@code", ""))
                if re.fullmatch(r"\d{4}年", t_name):
                    year_to_time[t_name] = t_code

    if len(cat01_codes) < len(CPI_CATEGORIES):
        raise ValueError(f"統計表({stats_data_id})から10大費目を特定できませんでした。")
    if require_person_axis and len(person_codes) < 3:
        raise ValueError(f"統計表({stats_data_id})から2〜4人の世帯人員コードを特定できませんでした。")
    if not year_to_time:
        raise ValueError(f"統計表({stats_data_id})から年次コードを特定できませんでした。")

    return {
        "tab_code": tab_code,
        "area_code": area_code,
        "cat01_codes": cat01_codes,
        "cat02_code": cat02_code,
        "person_codes": person_codes,
        "year_to_time": year_to_time,
    }


def _fetch_adult_multipliers_from_estat(app_id: str) -> dict:
    """e-Stat API から単身世帯（1人）と二人以上世帯（2〜4人）の支出を取得し、費目別倍率を計算する。

    テストでは、この関数を monkeypatch で差し替えてネット接続なしで動作確認できる。
    """
    single_meta = _inspect_kakei_meta(
        app_id,
        SINGLE_HOUSEHOLD_STATS_ID,
        household_type_keyword="単身世帯",
        require_person_axis=False,
    )
    multi_meta = _inspect_kakei_meta(
        app_id,
        MULTI_HOUSEHOLD_STATS_ID,
        household_type_keyword="二人以上の世帯",
        require_person_axis=True,
    )

    # 両方の統計表に共通して存在する最新年次を選ぶ（調査年のズレを防止）
    common_years = sorted(
        set(single_meta["year_to_time"].keys()) & set(multi_meta["year_to_time"].keys()),
        reverse=True,
    )
    if not common_years:
        raise ValueError("単身世帯と二人以上世帯で共通する調査年が見つかりませんでした。")

    # 最新年次から順にデータ取得を試みる
    for target_year in common_years[:3]:
        # 1. 単身世帯（1人）の1か月平均支出を取得
        s_params = {
            "appId": app_id,
            "statsDataId": SINGLE_HOUSEHOLD_STATS_ID,
            "lang": "J",
            "cdCat01": ",".join(single_meta["cat01_codes"].values()),
            "cdCat02": single_meta["cat02_code"],
            "cdTime": single_meta["year_to_time"][target_year],
            "limit": 500,
        }
        if single_meta["tab_code"]:
            s_params["cdTab"] = single_meta["tab_code"]
        if single_meta["area_code"]:
            s_params["cdArea"] = single_meta["area_code"]

        s_res = requests.get(f"{ESTAT_BASE_URL}/getStatsData", params=s_params, timeout=30)
        s_res.raise_for_status()
        s_data = s_res.json().get("GET_STATS_DATA", {})
        if str(s_data.get("RESULT", {}).get("STATUS")) != "0":
            continue

        # 2. 二人以上の世帯（2人・3人・4人）の1か月平均支出を取得
        m_params = {
            "appId": app_id,
            "statsDataId": MULTI_HOUSEHOLD_STATS_ID,
            "lang": "J",
            "cdCat01": ",".join(multi_meta["cat01_codes"].values()),
            "cdCat02": multi_meta["cat02_code"],
            "cdCat03": ",".join(multi_meta["person_codes"].values()),
            "cdTime": multi_meta["year_to_time"][target_year],
            "limit": 1000,
        }
        if multi_meta["tab_code"]:
            m_params["cdTab"] = multi_meta["tab_code"]
        if multi_meta["area_code"]:
            m_params["cdArea"] = multi_meta["area_code"]

        m_res = requests.get(f"{ESTAT_BASE_URL}/getStatsData", params=m_params, timeout=30)
        m_res.raise_for_status()
        m_data = m_res.json().get("GET_STATS_DATA", {})
        if str(m_data.get("RESULT", {}).get("STATUS")) != "0":
            continue

        # 単身世帯の金額を費目別に集計
        s_code_to_cat = {code: cat for cat, code in single_meta["cat01_codes"].items()}
        amounts: dict[str, dict[int, float]] = {cat: {} for cat in CPI_CATEGORIES}
        for val in _as_list(s_data.get("STATISTICAL_DATA", {}).get("DATA_INF", {}).get("VALUE")):
            cat_name = s_code_to_cat.get(str(val.get("@cat01", "")))
            if cat_name is None:
                continue
            num_val = pd.to_numeric(val.get("$"), errors="coerce")
            if pd.notna(num_val):
                amounts[cat_name][1] = float(num_val)

        # 二人以上世帯（2〜4人）の金額を費目別に集計
        m_code_to_cat = {code: cat for cat, code in multi_meta["cat01_codes"].items()}
        m_code_to_person = {code: num for num, code in multi_meta["person_codes"].items()}
        for val in _as_list(m_data.get("STATISTICAL_DATA", {}).get("DATA_INF", {}).get("VALUE")):
            cat_name = m_code_to_cat.get(str(val.get("@cat01", "")))
            person_num = m_code_to_person.get(str(val.get("@cat03", "")))
            if cat_name is None or person_num is None:
                continue
            num_val = pd.to_numeric(val.get("$"), errors="coerce")
            if pd.notna(num_val):
                amounts[cat_name][person_num] = float(num_val)

        # 大人1人を 1.00 とした支出倍率を算出
        # ※「教育」は子どものライフステージ別加算で計算するため、大人人数の変化では 1.00 固定とする
        multipliers: dict[str, dict[int, float]] = {}
        valid_count = 0
        for cat in CPI_CATEGORIES:
            if cat == "教育":
                multipliers[cat] = {1: 1.00, 2: 1.00, 3: 1.00, 4: 1.00}
                continue

            cat_amounts = amounts.get(cat, {})
            base_1 = cat_amounts.get(1, 0.0)
            if base_1 > 0 and all(n in cat_amounts and cat_amounts[n] >= 0 for n in (1, 2, 3, 4)):
                multipliers[cat] = {
                    1: 1.00,
                    2: round(cat_amounts[2] / base_1, 3),
                    3: round(cat_amounts[3] / base_1, 3),
                    4: round(cat_amounts[4] / base_1, 3),
                }
                valid_count += 1
            else:
                multipliers[cat] = DEFAULT_ADULT_MULTIPLIERS[cat].copy()

        if valid_count >= 5:
            return {
                "multipliers": multipliers,
                "single_stats_id": SINGLE_HOUSEHOLD_STATS_ID,
                "multi_stats_id": MULTI_HOUSEHOLD_STATS_ID,
                "survey_period": target_year,
            }

    raise ValueError("家計調査（世帯人員別）の有効なデータを取得できませんでした。")


def _read_cached_multipliers(cache_path: Path, max_age_days: int) -> dict | None:
    """保存済みのキャッシュJSONが有効期限内であれば読み込む。"""
    if not cache_path.exists():
        return None
    try:
        age_days = (time.time() - cache_path.stat().st_mtime) / (60 * 60 * 24)
        if age_days > max_age_days:
            return None
        raw = json.loads(cache_path.read_text(encoding="utf-8"))
        # JSONのキーは文字列になるため、人数キーを int に復元する
        restored = {
            cat: {int(k): float(v) for k, v in mults.items()}
            for cat, mults in raw["multipliers"].items()
        }
        return {
            "multipliers": restored,
            "single_stats_id": raw.get("single_stats_id", SINGLE_HOUSEHOLD_STATS_ID),
            "multi_stats_id": raw.get("multi_stats_id", MULTI_HOUSEHOLD_STATS_ID),
            "survey_period": raw.get("survey_period"),
        }
    except Exception:
        return None


def _write_cached_multipliers(cache_path: Path, payload: dict) -> None:
    """取得した倍率データをローカルキャッシュ（data/cache/）に保存する。"""
    try:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except OSError:
        pass


@st.cache_data(ttl=60 * 60 * 24, show_spinner="家計調査（世帯人員別）のデータを読み込んでいます…")
def load_adult_multipliers() -> dict:
    """e-Stat API の家計調査（世帯人員別）から大人人数別の支出倍率を読み込む（画面から呼ぶ入口）。

    優先順位：
    1. 有効期限内（30日以内）のキャッシュファイル（data/cache/household_adult_multipliers.json）
    2. e-Stat API から最新データを取得してキャッシュ保存
    3. APIキー未設定・通信失敗時は DEFAULT_ADULT_MULTIPLIERS にフォールバック

    Returns:
        {
            "multipliers": 費目別の大人人数（1〜4人）支出倍率辞書,
            "status": HOUSEHOLD_STATUS_FETCHED / CACHED / NO_KEY / FAILED,
            "single_stats_id": 単身世帯の統計表ID（フォールバック時は None）,
            "multi_stats_id": 二人以上世帯の統計表ID（フォールバック時は None）,
            "survey_period": 対象年次（フォールバック時は None）,
        }
    """
    cached = _read_cached_multipliers(HOUSEHOLD_CACHE_FILE, HOUSEHOLD_CACHE_MAX_AGE_DAYS)
    if cached is not None:
        return {**cached, "status": HOUSEHOLD_STATUS_CACHED}

    fallback = {
        "multipliers": {k: v.copy() for k, v in DEFAULT_ADULT_MULTIPLIERS.items()},
        "single_stats_id": None,
        "multi_stats_id": None,
        "survey_period": None,
    }

    app_id = get_secret(ESTAT_APP_ID)
    if not app_id:
        return {**fallback, "status": HOUSEHOLD_STATUS_NO_KEY}

    try:
        fetched = _fetch_adult_multipliers_from_estat(app_id)
    except Exception:
        return {**fallback, "status": HOUSEHOLD_STATUS_FAILED}

    _write_cached_multipliers(HOUSEHOLD_CACHE_FILE, fetched)
    return {**fetched, "status": HOUSEHOLD_STATUS_FETCHED}


def get_adult_multipliers() -> dict[str, dict[int, float]]:
    """大人人数別の費目別支出倍率を返す。

    出典：総務省統計局「家計調査（家計収支編）」（e-Stat API から取得、失敗時は目安係数を使用）。
    """
    return load_adult_multipliers()["multipliers"]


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
    adult_multipliers: dict[str, dict[int, float]] | None = None,
) -> tuple[pd.DataFrame, str]:
    """大人人数・子ども（ライフステージ別）・犬・猫の変化を踏まえた将来の月間支出を試算する。

    将来を予測するものではなく、目安の金額と物価上昇率を前提に置いた試算。

    出典：
    - 総務省統計局「家計調査（家計収支編）」（e-Stat API）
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
        adult_multipliers: 大人人数別の支出倍率（省略時は e-Stat API から取得した倍率を使用）

    Returns:
        (試算結果のDataFrame, 試算の列の列名)
    """
    multipliers = adult_multipliers if adult_multipliers is not None else get_adult_multipliers()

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


def plot_household_comparison(forecast_df: pd.DataFrame, future_col: str) -> alt.Chart:
    """今と試算の費目別の月間支出を並べた棒グラフを返す（Altair）。

    - 費目ごとに「今」と「◯年後の試算」の棒を並べる
    - 試算の棒は「大人の分」「子供の分」「犬・猫の分」の3段積み上げ（下から順に）
    - 色は src/chart_style.py の区別するための色（今＝青、大人の分＝オレンジ、子供の分＝黄、犬・猫の分＝紫）
    - マウスを乗せると、費目・内訳・金額と、その棒の合計が出る

    Args:
        forecast_df: calculate_household_forecast の結果
        future_col: 試算の列の列名（例：「5年後の試算」）
    Returns:
        Altair のグラフ（style_chart を付けたもの）
    """
    categories = forecast_df[COL_CATEGORY].astype(str).tolist()
    future_total = forecast_df[future_col].to_numpy(dtype=float)

    # 物価上昇率を反映したあとの内訳（大人の分・子供の分・犬・猫の分）を、反映前の割合で分ける
    # 倍率 = 試算の合計 ÷（大人の分 + 子供の分 + 犬・猫の分）、各内訳 = 反映前の内訳 × 倍率
    raw_sum = (forecast_df["大人変化後ベース"] + forecast_df["子供増分"] + forecast_df["ペット増分"]).to_numpy(dtype=float)
    inflation_ratio = np.divide(future_total, raw_sum, out=np.zeros_like(future_total), where=raw_sum > 0)

    label_now = "今"
    label_future = future_col
    parts = [   # （内訳の凡例の文, 反映前の列, 積む順）
        (f"{future_col}（大人の分）", "大人変化後ベース", 1),
        (f"{future_col}（子供の分）", "子供増分", 2),
        (f"{future_col}（犬・猫の分）", "ペット増分", 3),
    ]
    rows = []
    for i, category in enumerate(categories):
        now = round(float(forecast_df["現在（1か月平均）"].iloc[i]))
        rows.append({COL_CATEGORY: category, "時点": label_now, "内訳": label_now,
                     "金額": now, "順": 0, "合計": now})
        for label, column, order in parts:
            amount = round(float(forecast_df[column].iloc[i]) * inflation_ratio[i])
            if amount != 0:   # 0円の内訳は描かない（マウスを乗せたときに0円の段が出ないように）
                rows.append({COL_CATEGORY: category, "時点": label_future, "内訳": label,
                             "金額": amount, "順": order, "合計": round(future_total[i])})
    data = pd.DataFrame(rows)

    legend_labels = [label_now] + [label for label, _, _ in parts]
    chart = alt.Chart(data).mark_bar().encode(
        x=alt.X(f"{COL_CATEGORY}:N", title=None, sort=categories,
                # 費目名が重なっても間引かず、10個とも出す（斜めにして重なりを防ぐ）
                axis=alt.Axis(labelAngle=-45, labelLimit=0, labelOverlap=False)),
        xOffset=alt.XOffset("時点:N", sort=[label_now, label_future]),   # 費目の中で「今」と試算を並べる
        y=alt.Y("金額:Q", title=yen_title("月間支出"), stack="zero", axis=alt.Axis(format=FORMAT_YEN)),
        color=alt.Color(
            "内訳:N",
            scale=alt.Scale(domain=legend_labels, range=CATEGORY_COLORS[:1] + [CATEGORY_COLORS[1], CATEGORY_COLORS[4], CATEGORY_COLORS[3]]),
            # 凡例は1列（2列だと幅が狭い画面で右が切れるため）
            legend=alt.Legend(title=None, orient="bottom", columns=1, labelLimit=0, symbolSize=300),
        ),
        order=alt.Order("順:Q"),   # 試算の棒は下から大人の分 → 子供の分 → 犬・猫の分
        tooltip=[
            alt.Tooltip(f"{COL_CATEGORY}:N"),
            alt.Tooltip("内訳:N"),
            alt.Tooltip("金額:Q", title="金額（円）", format=FORMAT_YEN),
            alt.Tooltip("合計:Q", title="この棒の合計（円）", format=FORMAT_YEN),
        ],
    ).properties(
        # 高さは題名・費目の名前・下の凡例も含めた全体（画面で width="stretch" にすると、全体がこの高さに収まる）
        height=600, title="家族構成の変化による費目別の月間支出の比較",
    )
    return style_chart(chart)
