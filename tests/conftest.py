"""pytest の共通設定。

1. プロジェクトのルートを import の場所に入れる
   （pytest.ini の pythonpath = . と同じ。古い pytest や tests/ の中から実行したときの保険）

2. AppTest で main.py が毎回動くようにする
   Streamlit は main.py の隣に pages/ フォルダがあると、古い方式の複数画面（MPA v1）だと判定する。
   本物のサーバーでは main.py が st.navigation を呼んだ時点でこの判定が解除され、以後は毎回
   main.py（共通のサイドバー）から動く。ところが AppTest は動かすたびに判定をやり直すので、
   2回目以降は main.py を飛ばして画面のファイルだけを動かしてしまう（サイドバーが消える）。
   そこで、テストのときだけ「pages/ フォルダの方式は使っていない」に固定する。
"""

import sys
from pathlib import Path

import pytest
from streamlit.runtime.pages_manager import PagesManager

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture(autouse=True)
def use_st_navigation_only(monkeypatch):
    """AppTest でも st.navigation だけで画面を切り替えるようにする（上の説明の 2.）。"""
    original_init = PagesManager.__init__

    def init_without_pages_dir(self, *args, **kwargs):
        original_init(self, *args, **kwargs)
        PagesManager.uses_pages_directory = False

    monkeypatch.setattr(PagesManager, "__init__", init_without_pages_dir)
