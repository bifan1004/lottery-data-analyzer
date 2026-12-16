
import streamlit as st
import pandas as pd
import urllib.request
import json
from collections import Counter

st.set_page_config(
    page_title="彩票历史数据分析平台",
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
        content = response.read().decode("utf-8")
    obj = json.loads(content)
    records = []

    for item in obj["data"]:
        nums = item.get("numbers", [])
        if len(nums) == 3:
            records.append({
                "期号": str(item.get("issue", "")),
                "日期": str(item.get("date", "")),
                "百位": str(nums[0]),
                "十位": str(nums[1]),
                "个位": str(nums[2]),
                "开奖号码": " ".join(nums),
                "和值": sum(int(x) for x in nums),
                "跨度": max(int(x) for x in nums) - min(int(x) for x in nums),
                "奇数个数": sum(int(x) % 2 for x in nums),
                "销售额": item.get("sales", None)
            })

    return pd.DataFrame(records)

st.title("📊 彩票历史数据分析平台")
st.caption("排列三 · 福彩3D · 免费历史数据自动读取")

game = st.selectbox("选择彩种", ["福彩3D", "排列3"])
period = st.selectbox("选择分析期数", [100, 200, 500, 1000, 2000, 5000, "全部"])

if st.button("🔄 刷新历史数据"):
    st.cache_data.clear()

try:
    with st.spinner("正在读取免费历史开奖数据，请稍等……"):
        df = load_data(URLS[game])

    if df.empty:
        st.error("暂时没有读取到有效数据。")
        st.stop()

    if period == "全部":
        recent = df.copy()
    else:
        recent = df.tail(int(period)).copy()

    st.success(f"{game} 数据读取成功！共读取 {len(df)} 期。")

    latest = df.iloc[-1]

    st.subheader("一、最新开奖")
    st.metric("最新期号", latest["期号"])
    st.write(f"开奖日期：{latest['日期']}")
    st.title(f"🎯 {latest['开奖号码']}")

    st.subheader("二、数据概况")
    c1, c2, c3 = st.columns(3)
    c1.metric("历史总期数", len(df))
    c2.metric("本次分析期数", len(recent))
    c3.metric("最新期号", latest["期号"])

    st.subheader("三、最近历史开奖记录")
    st.dataframe(
        recent.tail(30).iloc[::-1],
        use_container_width=True,
        hide_index=True
    )

    st.subheader("四、百位、十位、个位号码频率")

    positions = ["百位", "十位", "个位"]

    for pos in positions:
        st.markdown(f"**{pos}号码统计**")
        counts = recent[pos].value_counts()
        table = pd.DataFrame({
            "号码": [str(i) for i in range(10)],
            "出现次数": [int(counts.get(str(i), 0)) for i in range(10)]
        })
        table = table.sort_values(
            "出现次数", ascending=False
        )
        st.dataframe(table, use_container_width=True, hide_index=True)
        st.bar_chart(table.set_index("号码"))

    st.subheader("五、号码遗漏统计")

    for pos in positions:
        gaps = {}
        values = recent[pos].tolist()[::-1]

        for digit in map(str, range(10)):
            gap = 0
            for value in values:
                if value == digit:
                    break
                gap += 1
            gaps[digit] = gap

        gap_table = pd.DataFrame({
            "号码": list(gaps.keys()),
            "当前遗漏期数": list(gaps.values())
        })
        gap_table = gap_table.sort_values(
            "当前遗漏期数", ascending=False
        )
        st.markdown(f"**{pos}当前遗漏**")
        st.dataframe(
            gap_table,
            use_container_width=True,
            hide_index=True
        )

    st.subheader("六、和值、跨度、奇偶统计")

    a, b, c = st.columns(3)
    a.metric("平均和值", round(recent["和值"].mean(), 2))
    b.metric("平均跨度", round(recent["跨度"].mean(), 2))
    c.metric("平均奇数个数", round(recent["奇数个数"].mean(), 2))

    st.markdown("**和值分布**")
    st.bar_chart(recent["和值"].value_counts().sort_index())

    st.markdown("**跨度分布**")
    st.bar_chart(recent["跨度"].value_counts().sort_index())

    st.markdown("**奇数个数分布**")
    st.bar_chart(recent["奇数个数"].value_counts().sort_index())

    st.subheader("七、历史数据下载")
    csv = df.to_csv(index=False).encode("utf-8-sig")
    st.download_button(
        "下载完整历史数据 CSV",
        data=csv,
        file_name=f"{game}_历史数据.csv",
        mime="text/csv"
    )

except Exception as e:
    st.error("数据读取失败，请检查网络后重试。")
    st.code(str(e))

st.divider()
st.caption(
    "数据来源：公开历史开奖数据集，每日自动更新。"
    "历史统计仅供研究参考，彩票开奖结果具有随机性，"
    "不能预测未来开奖结果，也不保证中奖。"
)
