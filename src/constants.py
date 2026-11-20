"""共通の定数（担当：メンバーA）。

ファイルのパス、家計簿の列、費目、データの選択肢、注意書きの文章をまとめる。
ほかのファイルでは、パスや列名を直接書かずにここの定数を使う。
"""

from pathlib import Path

# ---- パス ----
# このファイル（src/constants.py）の1つ上のフォルダがプロジェクトのルート。
# 今いるフォルダ（カレントディレクトリ）に頼らないので、
# 手元でも Streamlit Community Cloud でも、どこから起動しても同じように動く。
ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
CACHE_DIR = DATA_DIR / "cache"  # yfinance などで取得したデータ（gitに入れない）

# ---- 家計簿の列 ----
COL_DATE = "日付"
COL_KIND = "区分"
COL_CATEGORY = "費目"
COL_AMOUNT = "金額"
COL_MEMO = "メモ"
KAKEIBO_COLUMNS = [COL_DATE, COL_KIND, COL_CATEGORY, COL_AMOUNT, COL_MEMO]

# ---- 区分 ----
KIND_INCOME = "収入"
KIND_EXPENSE = "支出"
KINDS = [KIND_INCOME, KIND_EXPENSE]

# ---- 支出の費目（消費者物価指数の10大費目） ----
CPI_CATEGORIES = [
    "食料",
    "住居",
    "光熱・水道",
    "家具・家事用品",
    "被服及び履物",
    "保健医療",
    "交通・通信",
    "教育",
    "教養娯楽",
    "諸雑費",
]

# ---- データの選択肢 ----
DATA_STUDENT = "サンプル：大学生"
DATA_WORKER = "サンプル：社会人"
DATA_USER = "自分のデータ"
DATA_CHOICES = [DATA_STUDENT, DATA_WORKER, DATA_USER]

# サンプルの名前 → CSVのパス（どちらも架空のデータ）
SAMPLE_FILES = {
    DATA_STUDENT: DATA_DIR / "sample_kakeibo_student.csv",
    DATA_WORKER: DATA_DIR / "sample_kakeibo_worker.csv",
}

# ---- CSVの文字コード ----
# UTF-8（BOM付き）。Excelで開いても文字化けしない。
CSV_ENCODING = "utf-8-sig"

# ---- 物価上昇率のパターン（年率） ----
# B の src/cpi.py ができるまでの仮の値。CPIを取得できないときの予備にも使う。
# 将来の数字は予測ではなく、この前提を置いた試算として示す。
INFLATION_PATTERNS = {
    "低め": 0.01,
    "ふつう": 0.02,
    "高め": 0.03,
}
INFLATION_PATTERN_DEFAULT = "ふつう"

# ---- 注意書き ----
DISCLAIMER_FORECAST = "将来の数字は予測ではなく、前提を置いた試算です。"
DISCLAIMER_INVEST = "投資の結果は保証されず、投資の助言でもありません。"
