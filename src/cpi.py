"""CPIの取得と物価上昇率（担当：メンバーB）。

移す元のノートブック：notebooks/03_horie_spending_and_cpi.ipynb
移す予定の関数：fetch_estat、make_cpi_table、annual_rate_table、scenario_rates、
                item_median_rates、personal_inflation_rate など
- e-Stat の費目別の消費者物価指数の取得（アプリケーションIDは src/settings.py の get_secret("ESTAT_APP_ID") で読み、
  引数で受け取る。取得の関数には @st.cache_data を付けてよい）
- 物価上昇率（前年同月比、年率）と、低め・ふつう・高めの3パターン
- 自分の物価上昇率（自分の費目の割合で重み付け）
使う画面：app_pages/my_inflation.py、app_pages/living_cost.py、app_pages/home.py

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

# TODO（担当：メンバーB）：ここに関数を作る
import pandas as pd
import requests

from src.constants import CACHE_DIR, CPI_CATEGORIES

ESTAT = "https://api.e-stat.go.jp/rest/3.0/app/json"

# 2025年基準の消費者物価指数
CPI_STATS_DATA_ID = "0004052037"

# 2025年基準CPIの10大費目とe-Stat分類コード
CPI_CATEGORY_CODES = {
    "食料": "0002",
    "住居": "0045",
    "光熱・水道": "0054",
    "家具・家事用品": "0060",
    "被服及び履物": "0082",
    "保健医療": "0107",
    "交通・通信": "0111",
    "教育": "0118",
    "教養娯楽": "0122",
    "諸雑費": "0145",
}


def _as_list(value):
    """e-Statの応答をリスト形式に統一する。"""
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def search_estat(app_id, keyword, limit=20):
    """キーワードからe-Statの統計表を検索する。

    Args:
        app_id: e-StatのアプリケーションID。
        keyword: 検索するキーワード。
        limit: 最大取得件数。

    Returns:
        pandas.DataFrame: 統計表ID、統計名、タイトルをまとめた表。
    """
    if not app_id:
        raise ValueError("e-StatのアプリケーションIDが未設定です。")

    response = requests.get(
        f"{ESTAT}/getStatsList",
        params={
            "appId": app_id,
            "searchWord": keyword,
            "limit": limit,
            "lang": "J",
        },
        timeout=60,
    )
    response.raise_for_status()

    result = response.json()["GET_STATS_LIST"]
    tables = result.get("DATALIST_INF", {}).get("TABLE_INF", [])

    records = []

    for table in _as_list(tables):
        title = table.get("TITLE", "")
        if isinstance(title, dict):
            title = title.get("$", "")

        records.append({
            "統計表ID": table.get("@id", ""),
            "統計名": table.get("STATISTICS_NAME", ""),
            "タイトル": title,
        })

    return pd.DataFrame(
        records,
        columns=["統計表ID", "統計名", "タイトル"],
    )


def fetch_estat(app_id, stats_data_id, category_codes=None, limit=10000):
    """e-Statから指定した統計表のデータを取得する。

    Args:
        app_id: e-StatのアプリケーションID。
        stats_data_id: 取得する統計表ID。
        category_codes: 取得する費目コードのリスト。
        limit: 最大取得件数。

    Returns:
        dict: e-Stat APIから取得した統計データ。
    """
    if not app_id:
        raise ValueError("e-StatのアプリケーションIDが未設定です。")

    params = {
        "appId": app_id,
        "statsDataId": stats_data_id,
        "lang": "J",
        "cdTab": "1",
        "cdArea": "00000",
        "limit": limit,
    }

    if category_codes:
        params["cdCat01"] = ",".join(category_codes)

    response = requests.get(
        f"{ESTAT}/getStatsData",
        params=params,
        timeout=60,
    )
    response.raise_for_status()

    result = response.json()["GET_STATS_DATA"]

    status = result.get("RESULT", {})
    if str(status.get("STATUS")) != "0":
        raise RuntimeError(
            f"e-Stat APIエラー: {status.get('ERROR_MSG', '不明なエラー')}"
        )

    return result


def make_cpi_table(result):
    """e-Statの取得結果を年月・費目別のCPI指数表に変換する。

    Args:
        result: fetch_estat() が返した辞書。

    Returns:
        pandas.DataFrame: 年月・費目・CPI指数の表。
    """
    data = result.get("STATISTICAL_DATA", {})
    values = _as_list(data.get("DATA_INF", {}).get("VALUE", []))

    # e-Statの費目コードを日本語の費目名に変換する
    code_to_name = {
        code: name for name, code in CPI_CATEGORY_CODES.items()
    }
    code_to_name["0001"] = "総合"

    records = []

    for value in values:
        if value.get("@tab") != "1":
            continue
        if value.get("@area") != "00000":
            continue

        category = code_to_name.get(value.get("@cat01"))
        if category is None:
            continue

        # 時間コードの先頭4桁が年、末尾2桁が月
        time_code = str(value.get("@time", ""))
        if len(time_code) < 6:
            continue

        year = time_code[:4]
        month = time_code[-2:]
        if not month.isdigit() or not 1 <= int(month) <= 12:
            continue

        # 欠損値や数値以外のデータは除外する
        index_value = pd.to_numeric(value.get("$"), errors="coerce")
        if pd.isna(index_value):
            continue

        records.append({
            "年月": f"{year}-{month}",
            "費目": category,
            "CPI指数": float(index_value),
        })

    df = pd.DataFrame(
        records,
        columns=["年月", "費目", "CPI指数"],
    )

    return df.sort_values(
        ["年月", "費目"]
    ).reset_index(drop=True)


def annual_rate_table(cpi_df):
    """年月・費目別CPIから前年同月比を計算する。

    Args:
        cpi_df: 「年月」「費目」「CPI指数」を持つDataFrame。

    Returns:
        pandas.DataFrame: 前年同月比（％）を追加した表。
    """
    df = cpi_df.copy()

    # 年月を日付型に変換し、時系列順に並べる
    df["年月"] = pd.to_datetime(df["年月"], format="%Y-%m")
    df = df.sort_values(["費目", "年月"])

    # 同じ費目の12か月前のCPI指数と比較する
    previous = df[["年月", "費目", "CPI指数"]].copy()
    previous["年月"] = previous["年月"] + pd.DateOffset(years=1)
    previous = previous.rename(
        columns={"CPI指数": "前年同月CPI"}
    )

    df = df.merge(
        previous,
        on=["年月", "費目"],
        how="left",
        validate="one_to_one",
    )

    # 前年同月の指数が存在する場合のみ計算する
    df["前年同月比(%)"] = (
        (df["CPI指数"] / df["前年同月CPI"] - 1) * 100
    )
    df.loc[df["前年同月CPI"] <= 0, "前年同月比(%)"] = float("nan")

    df["年月"] = df["年月"].dt.strftime("%Y-%m")

    return df.sort_values(
        ["年月", "費目"]
    ).reset_index(drop=True)

def yearly_rate_table(cpi_df, n_years=10):
    """月次CPIから年平均の物価上昇率（小数）を計算する。"""

    df = cpi_df.copy()
    df["年月"] = pd.to_datetime(df["年月"])

    # 年月を行、費目を列とする表に変換
    monthly = df.pivot(
        index="年月",
        columns="費目",
        values="CPI指数",
    ).sort_index()

    # 年ごとの平均CPIとデータ件数を計算
    annual = monthly.groupby(monthly.index.year).mean()
    counts = monthly.groupby(monthly.index.year).count()

    # 12か月分そろっていない費目は計算対象外
    annual = annual.where(counts == 12)

    # 年の欠落があっても前年と正しく比較する
    if annual.empty:
        return annual

    annual = annual.reindex(
        range(annual.index.min(), annual.index.max() + 1)
    )

    # 前年の年間平均CPIと比較する
    rate = annual / annual.shift(1) - 1

    return rate.dropna(how="all").tail(n_years)

def scenario_rates(total_rate, quantiles=None):
    """過去の年間物価上昇率から3パターンを算出する。"""
    from src.constants import INFLATION_PATTERNS

    # 分位点の初期設定
    if quantiles is None:
        quantiles = {
            "低め": 0.25,
            "ふつう": 0.50,
            "高め": 0.75,
        }

    # 欠損値を除外する
    s = total_rate.dropna()

    # データがない場合は予備の設定値を使う
    if s.empty:
        return INFLATION_PATTERNS.copy()

    # 各分位点の物価上昇率を計算する
    return {
        name: float(s.quantile(q))
        for name, q in quantiles.items()
    }

def item_median_rates(annual_rate):
    """費目別の年間物価上昇率の中央値を計算する。"""

    # 総合を除き、費目別の中央値を計算する
    rates = annual_rate.drop(
        columns="総合",
        errors="ignore",
    ).median()

    # CPIの10大費目に限定する
    return rates.reindex(CPI_CATEGORIES)

def personal_inflation_rate(share, item_rates):
    """個人の支出割合を使って物価上昇率を計算する。"""

    # 支出割合と費目別上昇率を対応させる
    detail = pd.DataFrame({
        "支出割合": share,
        "費目別の上昇率": item_rates,
    }).dropna()

    # 支出がある費目だけを対象にする
    detail = detail[detail["支出割合"] > 0].copy()

    # 計算できる支出データがない場合
    if detail.empty:
        detail["影響（割合×上昇率）"] = 0.0
        return float("nan"), detail

    # 支出割合の合計が1になるように調整する
    detail["支出割合"] = (
        detail["支出割合"] / detail["支出割合"].sum()
    )

    # 費目ごとの物価上昇への影響を計算する
    detail["影響（割合×上昇率）"] = (
        detail["支出割合"] * detail["費目別の上昇率"]
    )

    # 個人の物価上昇率を計算する
    rate = float(detail["影響（割合×上昇率）"].sum())

    return rate, detail