"""貯金・投資の試算（担当：メンバーA）。

- 積立額・期間・預金金利・投資の年率・物価上昇率のパターンを入力欄で変える（どれもキーボードで数字を打てる）
- 一番伝えたい数字：物価上昇を考えた実質の価値で貯金と投資を比べた結果を、結果の見出しのすぐ下に大きな字で出す
  （元本との差が増えたら緑、減ったら赤）
- 元本・貯金・投資の金額と実質の価値（st.metric の6つの枠）は「くわしい数字」の折りたたみに入れる
- 推移の折れ線グラフ（Altair。src/chart_style.py の決まり）は折りたたまずに出す
- 折りたたみ：投資の年率の内訳、過去の実際の値動きで積み立てた場合（設計書にない追加の機能）
- 注意書き・試算の前提・出典を常に表示する
- 家計簿がなくても使える画面なので require_kakeibo() は呼ばない
- 物価上昇率の3パターンは e-Stat の消費者物価指数から計算する（取れなければ予備の値と警告を出す）
使う関数：src/savings.py（A。物価上昇率の計算は B の src/cpi.py）、src/state.py（入力の保存）
"""

import pandas as pd
import streamlit as st

from src import savings as sv
from src.state import (
    KEY_SAV_DEPOSIT_PCT,
    KEY_SAV_FUND,
    KEY_SAV_INFLATION,
    KEY_SAV_MANUAL_PCT,
    KEY_SAV_MONTHLY,
    KEY_SAV_RATE_CHOICE,
    KEY_SAV_YEARS,
    WIDGET_SAV_DEPOSIT_PCT,
    WIDGET_SAV_FUND,
    WIDGET_SAV_INFLATION,
    WIDGET_SAV_MANUAL_PCT,
    WIDGET_SAV_MONTHLY,
    WIDGET_SAV_RATE_CHOICE,
    WIDGET_SAV_YEARS,
    bind_widget,
    get_savings_conditions,
)
from src.ui import show_disclaimer

st.title("貯金・投資の試算")
st.markdown(
    "毎月積み立てたとき、貯金と投資で将来いくらになり、物価上昇を考えると今のお金でどのくらいの価値かを試算します。"
    "積立額・期間・投資の年率・物価上昇率のパターンなどを変えると、すぐ下の結果とグラフが変わります。"
)

# ---- 投資先（指数）を選ぶ ----
# 投資先によって値動きのデータと年率の選択肢が変わるので、ほかの入力より先に置く
fund_names = list(sv.FUNDS)
st.segmented_control(
    "投資先（指数）",
    fund_names,
    required=True,
    help="個別の銘柄は選べません。ほかの銘柄や商品の年率で試したいときは、投資の年率で「自分で入力」を選んでください。",
    **bind_widget(KEY_SAV_FUND, WIDGET_SAV_FUND, options=fund_names, default=sv.DEFAULT_FUND),
)
fund = get_savings_conditions()["fund"]
fund_info = sv.FUNDS[fund]

# ---- 値動きのデータ（選んだ指数・ドル円）を読み込む ----
market = sv.load_market_data(fund)
monthly = market["monthly"]
if market["status"] == sv.STATUS_STALE:
    st.warning(
        f"最新のデータを取得できなかったため、保存済みの {market['data_until']:%Y年%m月} 時点のデータを使っています。"
    )
elif market["status"] == sv.STATUS_NONE:
    st.error(
        "値動きのデータを取得できず、保存済みのデータもありません。"
        "投資の年率は「自分で入力」で試算します（下の「もう一度取得する」ボタンで取り直せます）。"
    )
if market["status"] in (sv.STATUS_STALE, sv.STATUS_NONE):
    # load_market_data は取得に失敗した結果も1日覚えてしまうので、
    # 覚えた結果を消してから画面を動かし直し、取得をやり直す
    if st.button("もう一度取得する", key="sav_retry_market", icon=":material/refresh:"):
        sv.load_market_data.clear()
        st.rerun()

# 選べる投資の年率（配当込み・円換算）。データがなければ空
if monthly is not None:
    table = sv.cagr_table(monthly, fund)
    rate_options = sv.invest_rate_options(table)
else:
    table = None
    rate_options = {}


def format_rate_choice(choice: str) -> str:
    """投資の年率の選択肢に、期間と年率を付けて表示する（例：全期間（2008年3月〜）年11.2%）。"""
    if choice in rate_options:
        opt = rate_options[choice]
        start = pd.Timestamp(opt["start"])
        return f"{choice}（{start.year}年{start.month}月〜）年{opt['rate']:.1%}"
    return choice


# ---- 入力 ----
st.subheader("試算の条件")
left, right = st.columns(2)
with left:
    st.number_input(
        "毎月の積立額（円）",
        min_value=sv.MONTHLY_MIN,
        max_value=sv.MONTHLY_MAX,
        step=sv.MONTHLY_STEP,
        **bind_widget(KEY_SAV_MONTHLY, WIDGET_SAV_MONTHLY),
    )
    # スライダーではなく数字の入力欄にする（キーボードで直接打てるように。＋−のボタンでも1年ずつ変えられる）
    st.number_input(
        "期間（年）",
        min_value=sv.YEARS_MIN,
        max_value=sv.YEARS_MAX,
        step=1,
        format="%d",
        **bind_widget(KEY_SAV_YEARS, WIDGET_SAV_YEARS),
    )
    st.number_input(
        "預金金利（年%）",
        min_value=sv.DEPOSIT_RATE_MIN_PCT,
        max_value=sv.DEPOSIT_RATE_MAX_PCT,
        step=0.05,
        format="%.2f",
        help="初期値の0.5%は、メガバンクの普通預金の金利（2026年11月2日から）です。",
        **bind_widget(KEY_SAV_DEPOSIT_PCT, WIDGET_SAV_DEPOSIT_PCT),
    )

with right:
    show_manual = True
    if rate_options:
        choices = list(rate_options) + [sv.RATE_MANUAL]
        st.radio(
            f"投資の年率（{fund}の過去の実績・{'配当込み' if fund_info['has_dividend'] else '配当を含まない'}・"
            f"{'円建て' if fund_info['currency'] == 'JPY' else '円換算'}）",
            choices,
            format_func=format_rate_choice,
            **bind_widget(KEY_SAV_RATE_CHOICE, WIDGET_SAV_RATE_CHOICE, options=choices),
        )
        show_manual = get_savings_conditions()["rate_choice"] == sv.RATE_MANUAL
    if show_manual:
        st.number_input(
            "投資の年率（年%、自分で入力）",
            min_value=sv.MANUAL_RATE_MIN_PCT,
            max_value=sv.MANUAL_RATE_MAX_PCT,
            step=0.5,
            format="%.1f",
            **bind_widget(KEY_SAV_MANUAL_PCT, WIDGET_SAV_MANUAL_PCT),
        )

    # 物価上昇率の3パターン（e-Stat の消費者物価指数から計算。取れなければ予備の値）
    inflation = sv.load_inflation_patterns()
    patterns = inflation["patterns"]
    st.segmented_control(
        "物価上昇率のパターン",
        list(patterns),
        required=True,
        format_func=lambda name: f"{name}（年{patterns[name]:.2%}）",
        **bind_widget(KEY_SAV_INFLATION, WIDGET_SAV_INFLATION, options=list(patterns)),
    )
    if inflation["status"] == sv.INFLATION_FETCHED:
        first, last = inflation["years"]
        st.caption(
            f"消費者物価指数（総合）の{first}〜{last}年の年ごとの上昇率から、"
            "低め＝25%分位点、ふつう＝中央値、高め＝75%分位点としています。"
        )
    else:
        reason = (
            "e-Stat のアプリケーションIDが設定されていない"
            if inflation["status"] == sv.INFLATION_NO_KEY
            else "e-Stat から物価のデータを取得できなかった"
        )
        st.warning(f"{reason}ため、2026年11月に計算しておいた物価上昇率（2016〜2025年）を使っています。")
        if st.button("物価のデータをもう一度取得する", key="sav_retry_inflation", icon=":material/refresh:"):
            # load_inflation_patterns は予備の値を使った結果も1日覚えてしまうので、消してから取り直す
            sv.load_inflation_patterns.clear()
            st.rerun()

# ---- 試算 ----
cond = get_savings_conditions()
monthly_amount = cond["monthly_amount"]
years = cond["years"]
deposit_rate = cond["deposit_rate"]
choice = cond["rate_choice"] if rate_options else sv.RATE_MANUAL
invest_rate = sv.resolve_invest_rate(choice, cond["manual_rate"], rate_options)
scenario = cond["inflation_pattern"]
inflation_rate = patterns[scenario]

sim = sv.build_simulation(monthly_amount, deposit_rate, invest_rate, years, {scenario: inflation_rate})
result = sv.summarize_simulation(sim, scenario)

# ---- 結果 ----
st.subheader(f"{years}年後の結果（試算）")


def colored_diff(diff: float) -> str:
    """元本との差を、増えたら緑・減ったら赤の字にする（st.markdown・st.subheader の色の書き方）。

    例：:green[+1,122,946円]、:red[−217,444円]（マイナスは見やすい全角の「−」にする）
    """
    if round(diff) == 0:
        return "±0円"
    text = f"{diff:+,.0f}円".replace("-", "−")
    return f":green[{text}]" if diff > 0 else f":red[{text}]"


# 一番伝えたい数字：物価上昇を考えた実質の価値で、貯金と投資を比べる（大きな字で2行）
st.markdown(f"**{years}年後の実質の価値**（今の物価で見たとき。物価上昇{scenario}：年{inflation_rate:.2%}）")
st.subheader(
    f"貯金 {result['saving_real']:,.0f}円（元本より {colored_diff(result['saving_real_diff'])}）", anchor=False
)
st.subheader(
    f"投資 {result['invest_real']:,.0f}円（元本より {colored_diff(result['invest_real_diff'])}）", anchor=False
)
st.caption(f"元本（積立額の累計）は {result['principal']:,.0f}円です。")


def format_diff(diff: float, principal: float) -> str:
    """元本との差を「+5,851,211円（+243.8%）」の形にする。

    増えた・減った割合 = 元本との差 ÷ 元本（元本が0円のときは割合を出さない）
    """
    text = f"{diff:+,.0f}円"
    if principal > 0:
        text += f"（{diff / principal:+.1%}）"
    return text


def show_metric(container, label: str, value: float, diff: float | None = None) -> None:
    """金額の st.metric を枠付きで出す。diff があれば元本との差と割合を色付きの矢印で出す（プラス緑・マイナス赤）。"""
    container.metric(
        label,
        f"{value:,.0f}円",
        delta=None if diff is None else format_diff(diff, result["principal"]),
        delta_description=None if diff is None else "元本との差（増えると緑）",  # 色の意味もカードに書く
        border=True,
        height="stretch",  # 矢印のない元本の枠も、同じ行のほかの枠と高さをそろえる
    )


def show_real_value_badge(container, diff: float) -> None:
    """実質の価値が元本を上回るか下回るかを、色付きのバッジで示す。"""
    if round(diff) == 0:   # 積立額が0円のときなど
        container.badge("元本と同じ", color="gray")
    elif diff > 0:
        container.badge("物価上昇を考えても元本より増える", icon=":material/trending_up:", color="green")
    else:
        container.badge("物価上昇で元本より目減りする", icon=":material/trending_down:", color="red")


# 2行 × 3列の枠：上の行は金額、下の行は実質の価値。列は 元本・貯金・投資
# （行ごとに st.columns を作り、同じ行の枠の高さと位置をそろえる）。細かい数字なので折りたたみに入れる
details = st.expander("くわしい数字（金額と実質の価値）")
details.caption(
    f"実質の価値＝今の物価で見たときの価値（物価上昇{scenario}：年{inflation_rate:.2%}）。"
    "矢印の数字は元本との差（かっこ内は元本に対する割合）です。"
)
details.markdown("**金額**")
c1, c2, c3 = details.columns(3)
show_metric(c1, "元本（積立額の累計）", result["principal"])
show_metric(c2, f"貯金の金額（年{deposit_rate:.2%}）", result["saving"], result["saving_diff"])
show_metric(c3, f"投資の金額（年{invest_rate:.1%}）", result["invest"], result["invest_diff"])

details.markdown("**実質の価値（今の物価で見たとき）**")
r1, r2, r3 = details.columns(3)
show_metric(r1, "元本の実質の価値（金利0%で置いておいた場合）", result["principal_real"], result["principal_real_diff"])
show_real_value_badge(r1, result["principal_real_diff"])
show_metric(r2, "貯金の実質の価値", result["saving_real"], result["saving_real_diff"])
show_real_value_badge(r2, result["saving_real_diff"])
show_metric(r3, "投資の実質の価値", result["invest_real"], result["invest_real_diff"])
show_real_value_badge(r3, result["invest_real_diff"])

st.altair_chart(
    sv.plot_simulation(sim, scenario, inflation_rate, years, monthly_amount, deposit_rate, invest_rate),
    width="stretch",
)

# ---- 折りたたみ ----
with st.expander("投資の年率の内訳"):
    if table is None:
        st.info("値動きのデータがないため、表示できません。")
    else:
        rate_cols = ["株価だけ（円換算）", "配当込み（円換算）", "株価だけ（ドル建て）", "配当込み（ドル建て）"]
        if fund_info["currency"] == "JPY":
            # 円建ての指数は換算しないので、ドル建ての列は出さない
            rate_cols = rate_cols[:2]
        st.dataframe(
            table[["銘柄", "期間", "開始", "終了"] + rate_cols].style.format({c: "{:.2%}" for c in rate_cols}),
            hide_index=True,
        )
        caption = (
            "年率＝(最後の価格÷最初の価格)^(1÷年数)−1（年平均成長率）。"
            "試算には「配当込み（円換算）」を使います。期間や為替で年率は大きく変わります。"
        )
        if not fund_info["has_dividend"]:
            caption += "日経平均は配当を含まない指数なので、配当込みの値も株価だけと同じです（実際の投資信託より低めに出ます）。"
        st.caption(caption)

with st.expander("過去の実際の値動きで積み立てた場合"):
    if monthly is None:
        st.info("値動きのデータがないため、表示できません。")
    elif monthly_amount <= 0:
        st.info("毎月の積立額を1円以上にすると表示します。")
    else:
        bt = sv.backtest_dca(monthly["total_jpy"], monthly_amount)
        charts = sv.plot_backtest(bt, fund, monthly_amount)   # 上下2段を縦に並べて出す
        st.altair_chart(charts.top, width="stretch")
        st.altair_chart(charts.bottom, width="stretch")
        bs = sv.summarize_backtest(bt)
        lines = [
            f"- 積立の期間：{bs['start']:%Y年%m月}〜{bs['end']:%Y年%m月}（{bs['months']}か月）",
            f"- 最後の元本 {bs['principal']:,.0f}円 → 評価額 {bs['value']:,.0f}円（元本の{bs['multiple']:.2f}倍）",
            f"- 元本割れしていた月：{bs['below_months']}か月（全体の{bs['below_share']:.0%}）",
        ]
        if bs["below_months"] > 0:
            lines.append(
                f"- 元本に対して最も下がった月：{bs['worst_month']:%Y年%m月}"
                f"（評価額は元本の{bs['worst_ratio']:.0%}）"
            )
        st.markdown("\n".join(lines))
        st.caption(
            "毎月初（前の月末の終値）に買い、月末の終値で評価した場合です。"
            "同じ期間でも、始めた時期によって結果は大きく変わります。"
        )

# ---- 注意書き・前提・出典（常に表示） ----
st.divider()
show_disclaimer(invest=True)
st.caption(
    "試算の前提：税金・手数料は考えません（NISAを想定）。毎月初に積み立て、月ごとに複利で増えるとします。"
    "投資の年率は過去の実績から決めた仮の値で、将来も同じになるとは限りません。"
)
if fund_info["currency"] == "JPY":
    source = f"出典：Yahoo! Finance（yfinance で取得）の {fund_info['source']}。"
else:
    source = (
        f"出典：Yahoo! Finance（yfinance で取得）の {fund_info['source']} と JPY=X（ドル円）。"
        "ドル建ての価格はドル円の月末のレートで円に換算しています。"
    )
st.caption(source)
st.caption(
    "物価上昇率の出典：総務省統計局「消費者物価指数」（2025年基準、全国・総合。e-Stat から取得）。"
    "このサービスは、政府統計総合窓口(e-Stat)のAPI機能を使用していますが、サービスの内容は国によって保証されたものではありません。"
)
