
import streamlit as st
import pandas as pd

st.set_page_config(
    page_title="彩票历史数据分析平台",
    page_icon="📊",
    layout="wide"
)

st.title("📊 彩票历史数据分析平台")
st.write("排列三、福彩3D历史数据综合分析工具")

st.info("请上传 CSV 格式的彩票历史开奖数据。")

uploaded_file = st.file_uploader(
    "选择历史开奖数据文件",
    type=["csv"]
)

if uploaded_file is not None:
    try:
        df = pd.read_csv(
            uploaded_file,
            dtype=str,
            encoding="utf-8-sig"
        )

        st.success("数据读取成功！")

        st.subheader("一、历史开奖数据")
        st.dataframe(df, use_container_width=True)

        st.subheader("二、数据基本情况")

        col1, col2, col3 = st.columns(3)

        with col1:
            st.metric("总记录数", len(df))

        with col2:
            st.metric("数据列数", len(df.columns))

        with col3:
            st.metric(
                "缺失单元格",
                int(df.isna().sum().sum())
            )

        st.subheader("三、号码出现频率统计")

        selected_columns = st.multiselect(
            "请选择要分析的号码列",
            options=list(df.columns)
        )

        if selected_columns:
            numbers = pd.Series(
                df[selected_columns].values.flatten()
            ).dropna().astype(str).str.strip()

            numbers = numbers[numbers != ""]

            frequency = (
                numbers.value_counts()
                .rename_axis("号码")
                .reset_index(name="出现次数")
            )

            st.dataframe(
                frequency,
                use_container_width=True
            )

            st.subheader("四、号码频率图")

            st.bar_chart(
                frequency.set_index("号码")["出现次数"]
            )
        else:
            st.warning("请先选择需要分析的号码列。")

    except Exception as e:
        st.error(f"数据读取失败：{e}")

else:
    st.write("等待上传历史开奖数据……")

st.caption(
    "免责声明：历史统计仅供数据研究参考，"
    "不能预测未来开奖结果，也不保证中奖。"
)
