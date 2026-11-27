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

# ---- 収入の費目（入力画面のプルダウンの選択肢） ----
# サンプルにあるのは 給与・賞与・アルバイト・仕送り。CSVを読み込むときは、これ以外の収入の費目も残す
INCOME_CATEGORIES = ["給与", "賞与", "アルバイト", "仕送り", "奨学金", "その他"]

# ---- 金額の範囲（入力・読み込み） ----
AMOUNT_MIN = 1             # 1円以上の整数
AMOUNT_MAX = 10_000_000    # 1件あたり1,000万円まで

# ---- 入力画面の年月の選択肢 ----
INPUT_MONTHS_BACK = 36     # 今月から過去36か月（3年分）

# ---- 固定費CSVの列（家計簿の列から日付を除いたもの） ----
FIXED_COST_COLUMNS = [COL_KIND, COL_CATEGORY, COL_AMOUNT, COL_MEMO]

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
# e-Stat の消費者物価指数を取得できないとき（アプリケーションIDがない・通信できないなど）の予備の値。
# 2026年11月27日に e-Stat（2025年基準の消費者物価指数、総合）から計算した値：
# 2016〜2025年の年ごとの物価上昇率の 25%分位点（低め）・中央値（ふつう）・75%分位点（高め）。
# ふだんは src/savings.py の load_inflation_patterns が e-Stat から計算し直した値を使う。
# 将来の数字は予測ではなく、この前提を置いた試算として示す。
INFLATION_PATTERNS = {
    "低め": 0.0010,
    "ふつう": 0.0073,
    "高め": 0.0269,
}
INFLATION_PATTERN_DEFAULT = "ふつう"

# ---- 注意書き ----
DISCLAIMER_FORECAST = "将来の数字は予測ではなく、前提を置いた試算です。"
DISCLAIMER_INVEST = "投資の結果は保証されず、投資の助言でもありません。"
