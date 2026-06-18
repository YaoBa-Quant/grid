import streamlit as st

def render_sidebar_nav():
    st.sidebar.header("大鸡腿工具箱")
    
    # 使用 st.page_link 自定义导航 (Streamlit 1.31+)
    # 路径相对于入口文件 (app.py)
    st.sidebar.page_link("app.py", label="首页监控", icon="🏠")
    st.sidebar.page_link("pages/1_strategy.py", label="标的分析", icon="📈")
    st.sidebar.page_link("pages/2_Portfolio_Calculator.py", label="资金分配", icon="🧮")
    st.sidebar.page_link("pages/9_help.py", label="系统说明", icon="📘")
    st.sidebar.page_link("pages/99_changelog.py", label="版本更新", icon="📝")
    
    st.sidebar.divider()
    st.sidebar.caption("v1.1.0 | By 瑶爸")