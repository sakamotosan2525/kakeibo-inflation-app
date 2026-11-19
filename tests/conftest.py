"""pytest の共通設定。

プロジェクトのルートを import の場所に入れる
（pytest.ini の pythonpath = . と同じ。古い pytest や tests/ の中から実行したときの保険）。
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
