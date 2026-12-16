
import streamlit as st
import pandas as pd
import urllib.request
import json
from collections import Counter

st.set_page_config(
    page_title="彩票专业数据分析平台",
    page_icon="📊",
    layout="wide"
)

URLS = {
    "福彩3D": "https://raw.githubusercontent.com/terry2010/china-lottery-caipiao-data/main/data/sd.json",
    "排列3": "https://raw.githubusercontent.com/terry2010/china-lottery-caipiao-data/main/data/pls.json"
}

@st.cache_data(ttl=3600)
def load_data(url):
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0"}
    )
    with urllib.request.urlopen(req, timeout=30) as response:
        obj = json.loads(response.read().decode("utf-8"))

    records = []

    for item in obj["data"]:
        nums = item.get("numbers", [])

        if len(nums) != 3:
            continue

        nums = [str(x).zfill(1) for x in nums]

        if not all(x in "0123456789" for x in nums):
            continue

        values = [int(x) for x in nums]
        distinct = len(set(nums))

        if distinct == 1:
            pattern = "豹子"
        elif distinct == 2:
            pattern = "组三"
        else:
            pattern = "组六"

        records.append({
            "期号": str(item.get("issue", "")),
            "日期": str(item.get("date", "")),
            "百位": nums[0],
            "十位": nums[1],
            "个位": nums[2],
            "开奖号码": "".join(nums),
            "和值": sum(values),
            "跨度": max(values) - min(values),
            "奇数个数": sum(x % 2 for x in values),
            "形态": pattern,
            "大小": "".join("大" if x >= 5 else "小" for x in values),
            "奇偶": "".join("奇" if x % 2 else "偶" for x in values),
            "012路": "".join(str(x % 3) for x in values)
        })

    df = pd.DataFrame(records)
    df = df.drop_duplicates(subset=["期号"])
    df = df.sort_values("日期").reset_index(drop=True)
    return df


def get_frequency(data, column):
    counts = data[column].value_counts()
    return pd.DataFrame({
        "号码": [str(i) for i in range(10)],
        "出现次数": [int(counts.get(str(i), 0)) for i in range(10)]
    })


def get_omissions(data, column):
    values = data[column].tolist()[::-1]
    result = []

    for digit in map(str, range(10)):
        gap = 0
        for value in values:
            if value == digit:
                break
            gap += 1

        result.append({
            "号码": digit,
            "当前遗漏": gap
        })

    return pd.DataFrame(result).sort_values(
        "当前遗漏", ascending=False
    )


def backtest(data, window=100, test_count=1000):
    if len(data) <= window:
        return None

    start = max(window, len(data) - test_count)
    results = []

    for i in range(start, len(data)):
        history = data.iloc[i-window:i]
        actual = data.iloc[i]

        predicted = []

        for col in ["百位", "十位", "个位"]:
            counts = history[col].value_counts()
            best = sorted(
                counts[counts == counts.max()].index.tolist()
            )[0]
            predicted.append(best)

        actual_nums = [
            actual["百位"],
            actual["十位"],
            actual["个位"]
        ]

        hits = sum(
            p == a for p, a in zip(predicted, actual_nums)
        )

        results.append({
            "期号": actual["期号"],
            "预测号码": "".join(predicted),
            "实际号码": actual["开奖号码"],
            "命中位置数": hits,
            "直选全中": int("".join(predicted) == actual["开奖号码"])
        })

    return pd.DataFrame(results)


st.title("📊 彩票专业数据分析平台")
st.caption("福彩3D · 排列3 · 历史统计与滚动回测")

game = st.selectbox("选择彩种", ["福彩3D", "排列3"])

period = st.selectbox(
    "选择分析期数",
    [10, 30, 100, 200, 500, 1000, 2000, 5000, "全部"],
    index=3
)

if st.button("🔄 刷新历史数据"):
    st.cache_data.clear()

try:
    with st.spinner("正在读取历史数据……"):
        df = load_data(URLS[game])

    if df.empty:
        st.error("没有读取到有效数据。")
        st.stop()

    if period == "全部":
        recent = df.copy()
    else:
        recent = df.tail(int(period)).copy()

    latest = df.iloc[-1]

    st.success(
        f"{game}读取成功！历史共 {len(df)} 期，"
        f"本次分析 {len(recent)} 期。"
    )

    st.subheader("一、最新开奖")

    a, b, c = st.columns(3)
    a.metric("最新期号", latest["期号"])
    b.metric("开奖日期", latest["日期"])
    c.metric("开奖号码", latest["开奖号码"])

    st.subheader("二、历史开奖记录")

    st.dataframe(
        recent.iloc[::-1],
        use_container_width=True,
        hide_index=True
    )

    st.subheader("三、近10期、30期、100期冷热交叉分析")

    for col in ["百位", "十位", "个位"]:
        st.markdown(f"**{col}**")
        rows = []

        for n in [10, 30, 100]:
            sample = df.tail(min(n, len(df)))
            counts = sample[col].value_counts()

            for digit in map(str, range(10)):
                rows.append({
                    "统计范围": f"近{n}期",
                    "号码": digit,
                    "出现次数": int(counts.get(digit, 0))
                })

        cross = pd.DataFrame(rows)
        pivot = cross.pivot(
            index="号码",
            columns="统计范围",
            values="出现次数"
        )
        st.dataframe(pivot, use_container_width=True)

    st.subheader("四、三个位置的号码频率")

    for col in ["百位", "十位", "个位"]:
        st.markdown(f"**{col}频率**")
        freq = get_frequency(recent, col)
        st.bar_chart(freq.set_index("号码"))
        st.dataframe(freq, hide_index=True)

    st.subheader("五、当前遗漏统计")

    for col in ["百位", "十位", "个位"]:
        st.markdown(f"**{col}遗漏**")
        st.dataframe(
            get_omissions(recent, col),
            use_container_width=True,
            hide_index=True
        )

    st.subheader("六、组三、组六、豹子形态")

    shape_counts = recent["形态"].value_counts()
    shape_table = pd.DataFrame({
        "形态": ["组三", "组六", "豹子"],
        "出现次数": [
            int(shape_counts.get("组三", 0)),
            int(shape_counts.get("组六", 0)),
            int(shape_counts.get("豹子", 0))
        ]
    })

    st.bar_chart(shape_table.set_index("形态"))
    st.dataframe(shape_table, hide_index=True)

    st.subheader("七、大小、奇偶、012路")

    for col in ["大小", "奇偶", "012路"]:
        st.markdown(f"**{col}分布**")
        counts = recent[col].value_counts()
        table = counts.rename_axis("组合").reset_index(
            name="出现次数"
        )
        st.bar_chart(table.set_index("组合"))

    st.subheader("八、和值和跨度")

    x, y, z = st.columns(3)
    x.metric("平均和值", round(recent["和值"].mean(), 2))
    y.metric("平均跨度", round(recent["跨度"].mean(), 2))
    z.metric("平均奇数个数", round(recent["奇数个数"].mean(), 2))

    st.markdown("**和值分布**")
    st.bar_chart(recent["和值"].value_counts().sort_index())

    st.markdown("**跨度分布**")
    st.bar_chart(recent["跨度"].value_counts().sort_index())

    st.subheader("九、历史滚动回测")

    window = st.selectbox(
        "回测使用多少期历史数据统计号码频率",
        [30, 50, 100, 200],
        index=2
    )

    test_count = st.selectbox(
        "回测多少期",
        [100, 300, 500, 1000],
        index=2
    )

    bt = backtest(df, window, test_count)

    if bt is None or bt.empty:
        st.warning("历史数据不足，暂时无法回测。")
    else:
        total = len(bt)
        position_hits = int(bt["命中位置数"].sum())
        exact_hits = int(bt["直选全中"].sum())

        p, q, r = st.columns(3)
        p.metric("回测期数", total)
        q.metric(
            "位置命中率",
            f"{position_hits / (total * 3) * 100:.2f}%"
        )
        r.metric(
            "直选全中率",
            f"{exact_hits / total * 100:.3f}%"
        )

        st.caption(
            "回测方法：每一期只使用该期开奖之前的历史数据，"
            "分别选出三个位置出现次数最多的号码。"
        )

        st.dataframe(
            bt.iloc[::-1].head(100),
            use_container_width=True,
            hide_index=True
        )

    st.subheader("十、下载历史数据")

    csv = df.to_csv(index=False).encode("utf-8-sig")

    st.download_button(
        "下载完整历史数据 CSV",
        data=csv,
        file_name=f"{game}_历史分析数据.csv",
        mime="text/csv"
    )

except Exception as e:
    st.error("数据读取或分析出现问题。")
    st.exception(e)

st.divider()

st.caption(
    "免责声明：本平台只进行历史数据统计和回测。"
    "彩票开奖结果具有随机性，历史频率、遗漏和回测"
    "不能预测未来开奖结果，也不保证中奖。"
)
