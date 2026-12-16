
import json
import urllib.request
from collections import Counter
from itertools import product

import pandas as pd
import streamlit as st

st.set_page_config(page_title="彩票高级数据分析平台", page_icon="📊", layout="wide")

URLS = {
    "福彩3D": "https://raw.githubusercontent.com/terry2010/china-lottery-caipiao-data/main/data/sd.json",
    "排列3": "https://raw.githubusercontent.com/terry2010/china-lottery-caipiao-data/main/data/pls.json",
}
POSITIONS = ["百位", "十位", "个位"]


@st.cache_data(ttl=3600)
def load_data(url):
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=30) as response:
        obj = json.loads(response.read().decode("utf-8"))

    records = []
    for item in obj.get("data", []):
        raw = item.get("numbers", [])
        if isinstance(raw, int):
            nums = list(str(raw).zfill(3))
        elif isinstance(raw, str):
            nums = list(raw.strip().zfill(3))
        else:
            nums = [str(x).strip() for x in raw]
        if len(nums) != 3 or not all(x in "0123456789" for x in nums):
            continue

        values = [int(x) for x in nums]
        number = "".join(nums)
        distinct = len(set(nums))
        pattern = "豹子" if distinct == 1 else ("组三" if distinct == 2 else "组六")
        records.append({
            "期号": str(item.get("issue", "")),
            "日期": str(item.get("date", "")),
            "百位": nums[0], "十位": nums[1], "个位": nums[2],
            "开奖号码": number,
            "和值": sum(values),
            "跨度": max(values) - min(values),
            "奇数个数": sum(v % 2 for v in values),
            "形态": pattern,
            "大小": "".join("大" if v >= 5 else "小" for v in values),
            "奇偶": "".join("奇" if v % 2 else "偶" for v in values),
            "012路": "".join(str(v % 3) for v in values),
        })

    df = pd.DataFrame(records)
    if df.empty:
        return df
    df = df.drop_duplicates(subset=["期号"])
    return df.sort_values(["日期", "期号"]).reset_index(drop=True)


def frequency_table(data, column):
    counts = data[column].value_counts()
    return pd.DataFrame({"号码": list("0123456789"),
                         "出现次数": [int(counts.get(str(d), 0)) for d in range(10)]})


def omission_table(data, column):
    values = data[column].astype(str).tolist()[::-1]
    rows = []
    for digit in "0123456789":
        gap = 0
        for value in values:
            if value == digit:
                break
            gap += 1
        rows.append({"号码": digit, "当前遗漏": gap})
    return pd.DataFrame(rows).sort_values("当前遗漏", ascending=False)


def scaled_map(raw_map):
    if not raw_map:
        return {}
    maximum = max(raw_map.values())
    if maximum <= 0:
        return {key: 0.0 for key in raw_map}
    return {key: value / maximum for key, value in raw_map.items()}


def build_rankings(history):
    """所有000-999组合的相对评分，不是中奖概率。"""
    if len(history) < 10:
        return pd.DataFrame()

    position_raw = []
    for col in POSITIONS:
        combined = {str(d): 0.0 for d in range(10)}
        for size, weight in [(10, 0.15), (30, 0.25), (100, 0.35), (200, 0.25)]:
            sample = history.tail(min(size, len(history)))
            counts = sample[col].astype(str).value_counts()
            for digit in combined:
                combined[digit] += weight * counts.get(digit, 0) / max(len(sample), 1)
        position_raw.append(scaled_map(combined))

    pair_raw = []
    for left, right in [("百位", "十位"), ("十位", "个位"), ("百位", "个位")]:
        counts = Counter(zip(history[left].astype(str), history[right].astype(str)))
        pair_raw.append(scaled_map(counts))

    number_counts = Counter(history["开奖号码"].astype(str))
    triple_scores = scaled_map(number_counts)
    sum_scores = scaled_map(Counter(history["和值"].astype(int)))
    span_scores = scaled_map(Counter(history["跨度"].astype(int)))
    shape_scores = scaled_map(Counter(history["形态"].astype(str)))
    big_scores = scaled_map(Counter(history["大小"].astype(str)))
    parity_scores = scaled_map(Counter(history["奇偶"].astype(str)))
    road_scores = scaled_map(Counter(history["012路"].astype(str)))

    rows = []
    for digits in product("0123456789", repeat=3):
        number = "".join(digits)
        values = [int(x) for x in digits]
        distinct = len(set(digits))
        shape = "豹子" if distinct == 1 else ("组三" if distinct == 2 else "组六")
        big = "".join("大" if x >= 5 else "小" for x in values)
        parity = "".join("奇" if x % 2 else "偶" for x in values)
        road = "".join(str(x % 3) for x in values)
        total = sum(values)
        span = max(values) - min(values)

        position_score = sum(position_raw[i].get(digits[i], 0) for i in range(3)) / 3
        pair_score = sum([
            pair_raw[0].get((digits[0], digits[1]), 0),
            pair_raw[1].get((digits[1], digits[2]), 0),
            pair_raw[2].get((digits[0], digits[2]), 0),
        ]) / 3
        triple_score = triple_scores.get(number, 0)
        sum_score = sum_scores.get(total, 0)
        span_score = span_scores.get(span, 0)
        shape_score = shape_scores.get(shape, 0)
        big_score = big_scores.get(big, 0)
        parity_score = parity_scores.get(parity, 0)
        road_score = road_scores.get(road, 0)
        structure_score = (big_score + parity_score + road_score) / 3

        score = (
            0.40 * position_score + 0.18 * pair_score + 0.06 * triple_score
            + 0.10 * sum_score + 0.06 * span_score + 0.08 * shape_score
            + 0.04 * big_score + 0.04 * parity_score + 0.04 * road_score
        ) * 100
        rows.append({
            "参考号码": number, "综合评分": round(score, 2),
            "位置分": round(position_score * 100, 1),
            "组合分": round(pair_score * 100, 1),
            "和值分": round(sum_score * 100, 1),
            "跨度分": round(span_score * 100, 1),
            "形态分": round(shape_score * 100, 1),
            "结构分": round(structure_score * 100, 1),
            "形态": shape, "和值": total, "跨度": span,
            "大小": big, "奇偶": parity, "012路": road,
        })

    result = pd.DataFrame(rows)
    return result.sort_values(["综合评分", "参考号码"], ascending=[False, True]).reset_index(drop=True)


def make_backtest(data, window=100, test_count=100):
    start = max(window, len(data) - test_count)
    results = []
    for index in range(start, len(data)):
        history = data.iloc[index - window:index]
        ranked = build_rankings(history).head(10)
        if ranked.empty:
            continue
        actual = str(data.iloc[index]["开奖号码"])
        top_numbers = ranked["参考号码"].tolist()
        top1 = top_numbers[0]
        results.append({
            "期号": data.iloc[index]["期号"],
            "前10组参考": "、".join(top_numbers),
            "实际号码": actual,
            "第一名直选命中": int(top1 == actual),
            "前10组包含开奖号": int(actual in top_numbers),
            "第一名命中位置数": sum(a == b for a, b in zip(top1, actual)),
        })
    return pd.DataFrame(results)


def render_game(game, period, backtest_window, backtest_count):
    st.header(f"{game} · 高级分析与每期参考")
    try:
        with st.spinner(f"正在读取{game}历史数据并计算模型……"):
            data = load_data(URLS[game])
        if data.empty:
            st.error("没有读取到有效历史数据。")
            return

        recent = data.tail(min(period, len(data))).copy()
        latest = data.iloc[-1]
        a, b, c = st.columns(3)
        a.metric("历史总期数", f"{len(data):,}")
        b.metric("最新期号", latest["期号"])
        c.metric("最新开奖号码", latest["开奖号码"])
        st.caption(f"最新数据日期：{latest['日期']}；当前统计范围：近{len(recent)}期。")

        st.subheader("一、每期10组综合参考号码")
        model_history = data.tail(min(200, len(data)))
        ranked = build_rankings(model_history)
        if ranked.empty:
            st.warning("历史数据不足，暂时不能生成参考排名。")
        else:
            top10 = ranked.head(10).copy()
            top10.insert(0, "排名", range(1, len(top10) + 1))
            st.dataframe(top10[["排名", "参考号码", "综合评分", "位置分", "组合分", "和值分", "跨度分", "形态分", "结构分", "形态", "和值", "跨度", "大小", "奇偶", "012路"]], use_container_width=True, hide_index=True)
            st.caption("综合评分是本模型内部的相对排序分数，不是中奖概率，也不是命中保证。模型使用近10/30/100/200期位置频率，以及两码组合、历史号码、和值、跨度、形态和结构分布。")

            st.markdown("**福彩3D专用：1胆＋5拖（数字热度参考）**" if game == "福彩3D" else "**排列三：百位、十位、个位候选数字**")
            digit_counts = Counter()
            for col in POSITIONS:
                digit_counts.update(model_history[col].astype(str).tolist())
            digit_rank = sorted("0123456789", key=lambda d: (-digit_counts[d], d))
            if game == "福彩3D":
                st.success(f"胆码参考：{digit_rank[0]}　|　拖码参考：{'、'.join(digit_rank[1:6])}")
                st.caption("此处按近200期三个位置的数字合并频次排序，仅作为数字池参考；不代表胆码更容易开出。")
            else:
                cols = st.columns(3)
                for col_ui, col_data in zip(cols, POSITIONS):
                    counts = model_history[col_data].astype(str).value_counts()
                    choices = sorted("0123456789", key=lambda d: (-counts.get(d, 0), d))[:5]
                    col_ui.metric(f"{col_data}前5候选", " ".join(choices))

        st.subheader("二、近10/30/100期冷热交叉")
        for col in POSITIONS:
            rows = []
            for size in [10, 30, 100]:
                sample = data.tail(min(size, len(data)))
                counts = sample[col].astype(str).value_counts()
                for digit in "0123456789":
                    rows.append({"号码": digit, f"近{size}期": int(counts.get(digit, 0))})
            cross = pd.DataFrame(rows).groupby("号码", as_index=False).first()
            for size in [10, 30, 100]:
                sample = data.tail(min(size, len(data)))
                counts = sample[col].astype(str).value_counts()
                cross[f"近{size}期"] = cross["号码"].map(lambda d: int(counts.get(d, 0)))
            st.markdown(f"**{col}**")
            st.dataframe(cross, use_container_width=True, hide_index=True)

        st.subheader("三、位置频率与当前遗漏")
        for col in POSITIONS:
            left, right = st.columns(2)
            with left:
                st.markdown(f"**{col}出现频率**")
                freq = frequency_table(recent, col)
                st.bar_chart(freq.set_index("号码"))
            with right:
                st.markdown(f"**{col}当前遗漏**")
                st.dataframe(omission_table(recent, col), use_container_width=True, hide_index=True)

        st.subheader("四、形态、大小、奇偶、012路")
        x, y, z = st.columns(3)
        x.metric("组三", int((recent["形态"] == "组三").sum()))
        y.metric("组六", int((recent["形态"] == "组六").sum()))
        z.metric("豹子", int((recent["形态"] == "豹子").sum()))
        for col in ["形态", "大小", "奇偶", "012路"]:
            st.markdown(f"**{col}分布**")
            st.bar_chart(recent[col].value_counts())

        st.subheader("五、和值、跨度与历史开奖记录")
        x, y, z = st.columns(3)
        x.metric("平均和值", round(recent["和值"].mean(), 2))
        y.metric("平均跨度", round(recent["跨度"].mean(), 2))
        z.metric("平均奇数个数", round(recent["奇数个数"].mean(), 2))
        st.dataframe(recent.iloc[::-1], use_container_width=True, hide_index=True)

        st.subheader("六、滚动历史回测（每期只使用此前数据）")
        if len(data) <= backtest_window:
            st.warning("历史数据不足以按当前回测窗口运行。")
        else:
            with st.spinner("正在进行滚动回测，请稍候……"):
                bt = make_backtest(data, backtest_window, backtest_count)
            if bt.empty:
                st.warning("没有可用的回测结果。")
            else:
                total = len(bt)
                top1_hits = int(bt["第一名直选命中"].sum())
                top10_hits = int(bt["前10组包含开奖号"].sum())
                pos_hits = int(bt["第一名命中位置数"].sum())
                m1, m2, m3, m4 = st.columns(4)
                m1.metric("实际回测期数", total)
                m2.metric("第一名直选命中", f"{top1_hits}期 ({top1_hits / total * 100:.2f}%)")
                m3.metric("前10组包含开奖号", f"{top10_hits}期 ({top10_hits / total * 100:.2f}%)")
                m4.metric("第一名位置命中率", f"{pos_hits / (total * 3) * 100:.2f}%")
                st.caption("回测是历史模拟，不代表未来表现。前10组包含开奖号的比例也不能直接当作真实投注收益率。")
                st.dataframe(bt.iloc[::-1].head(100), use_container_width=True, hide_index=True)

        csv = data.to_csv(index=False).encode("utf-8-sig")
        st.download_button(f"下载{game}完整历史数据CSV", csv, f"{game}_历史数据.csv", "text/csv")
    except Exception as error:
        st.error(f"{game}数据读取或分析失败，请把下面的报错内容发给我。")
        st.exception(error)


st.title("📊 彩票高级数据分析与号码参考系统")
st.caption("福彩3D + 排列三｜双彩种并行分析｜10组参考号码｜多模型评分｜滚动回测")

left, right, third = st.columns(3)
with left:
    period = st.selectbox("历史统计展示范围", [100, 200, 500, 1000, 2000, 5000, "全部"], index=1)
with right:
    backtest_window = st.selectbox("回测历史窗口", [100, 200, 500], index=0)
with third:
    backtest_count = st.selectbox("回测多少期", [50, 100, 200, 300], index=1)

if st.button("🔄 刷新两个彩种的历史数据"):
    st.cache_data.clear()
    st.rerun()

period_value = 1000000 if period == "全部" else int(period)
tab_3d, tab_pl3 = st.tabs(["福彩3D", "排列三"])
with tab_3d:
    render_game("福彩3D", period_value, backtest_window, backtest_count)
with tab_pl3:
    render_game("排列3", period_value, backtest_window, backtest_count)

st.divider()
st.caption("免责声明：本工具仅依据公开历史数据进行统计、排序和历史模拟。彩票开奖结果具有随机性，历史频率、遗漏、模型评分及回测均不能预测未来开奖结果，也不保证中奖。请理性娱乐。")
