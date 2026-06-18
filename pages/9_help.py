import streamlit as st
from core.navbar import render_sidebar_nav

st.set_page_config(
    page_title="系统说明",
    page_icon="📘",
    layout="wide"
)

render_sidebar_nav()

st.title("📘 大鸡腿 ETF 智能量化交易系统")

st.markdown("""
---

### 1. 设计哲学：穿越牛熊的“反脆弱”系统
本系统不仅仅是一个行情查看工具，而是一套完整的**交易体系**。它的核心设计理念是塔勒布的“反脆弱”思想——在不确定的市场波动中获益。

大多数散户亏损的原因在于：**高位追涨（估值过高）** 和 **倒在黎明前（无法承受波动）**。
本系统通过**“双轮驱动”**模型解决这两个痛点：
*   **安全垫逻辑**：利用估值模型锁定“哪怕跌也跌不到哪里去”的底部区域。
*   **现金流逻辑**：利用网格策略在震荡中不断赚取差价，降低持仓成本。

---

### 2. 核心交易逻辑深度解析

#### 🛡️ 第一道防线：估值安全边际 (Valuation Moat)
系统并不预测未来涨跌，而是通过**历史大数据的相对位置**来判断当前的性价比。

*   **相对估值模型**：
    *   系统实时追踪各大指数过去 5-10 年的市盈率 (PE) 和市净率 (PB) 数据。
    *   **核心逻辑**：当一个标的估值处于历史极低位置（如“机会区”），意味着市场情绪极度悲观。此时虽然可能继续下跌，但**赔率极高**。系统会自动提示分批建仓信号。
    *   **周期性调整**：针对强周期行业（如资源、航运）和弱周期行业（如消费、医药），系统内部采用了不同的权重因子，避免陷入“低估值陷阱”。

#### 🌊 第二道防线：自适应动态网格 (Adaptive Grid)
普通的网格交易是“死网格”（固定间距），容易在单边行情中破网。本系统采用**自适应动态网格**算法：

*   **波动率自适应**：
    *   系统会计算标的近期的真实波动幅度 (Volatility)。
    *   **高波动时**：自动扩大网格间距。这能让你在暴涨暴跌中捕捉更大的利润，同时防止过早打光子弹。
    *   **低波动时**：自动缩小网格间距。这能让你在死气沉沉的织布行情中，也能频繁成交，积少成多。
*   **压力测试**：
    *   系统内置压力测试模型，会计算“如果从当前价格再跌 30%，你的网格是否还能撑得住”。只有通过压力测试的参数，才会被推荐。

#### ⚖️ 仓位管理：混合双打策略
*   **底仓管理**：
    *   **正常情况**：基于“估值分位”和“价格位置”的综合打分。估值越低、价格越低，底仓越高。
    *   **特殊情况**：对于无估值数据（如商品/债券ETF）或估值失效的标的，系统会自动降级为**“单打模式”**，仅依据“价格位置 (Price Rank)”来决定底仓，避免被错误的默认值误导。
*   **网格仓位**：用于捕捉波动。
*   **趋势保护**：系统会监控长周期趋势（月线/周线）。在明显的单边下跌趋势中，即使估值很低，系统也会建议降低网格密度，防止“接飞刀”。

---

### 3. 数据与风控机制

#### 🧠 多源数据融合引擎
本系统底层对接了**机构级金融数据终端**，确保数据的准确性与时效性。
*   **数据清洗**：系统会自动剔除除权除息、停牌等产生的数据噪音，还原最真实的K线走势。
*   **智能合成**：对于跨市场标的（如港股通、美股ETF），系统会自动进行汇率折算和交易时间对齐。

#### 🔒 智能风控系统
为了保障交易安全，系统内置了多重保护机制：
*   **并发更新锁**：防止多人操作导致的数据冲突。
*   **冷却保护**：避免频繁刷新导致的数据失真。
*   **数据完整性校验**：每次计算前，系统都会自动校验历史数据的连续性，一旦发现数据缺失（如节假日导致的中断），会自动触发修复程序，确保策略信号绝不基于错误数据产生。

---

### 4. 使用建议

1.  **相信概率，而非预测**：不要试图去猜明天是涨是跌。只要系统显示处于“低估区域”，且网格参数通过了压力测试，就坚决执行。
2.  **耐心是最大的杠杆**：网格交易的收益是非线性的。在震荡期积累的微小利润，会在趋势到来时形成巨大的复利效应。
3.  **定期体检**：建议每周登录系统查看一次“策略分析”页面，根据最新的波动率微调你的网格挂单。

---

> *"在别人贪婪时恐惧，在别人恐惧时贪婪。" —— 系统的每一个信号，都是这句话的量化实践。*
""")

st.markdown("""
---

### 5. 加入社区
""")

def show_contact_card():
    """
    显示联系方式卡片
    """
    import os
    
    st.markdown("""
    <div style="background-color: #fce4ec; padding: 20px; border-radius: 10px; border: 2px dashed #FF2442; text-align: center; margin-bottom: 20px;">
        <h3 style="color: #c2185b; margin: 0;">🤝 加入量化实战交流群</h3>
        <p style="color: #555; margin-top: 10px;">获取最新策略代码 · 探讨量化思路 · 结识志同道合的伙伴</p>
    </div>
    """, unsafe_allow_html=True)
    
    c1, c2 = st.columns([1, 2])
    with c1:
        # 尝试加载二维码
        qr_files = ["wechat_qr.jpg", "wechat_qr.png", "qrcode.jpg", "qrcode.png"]
        found_qr = False
        for f in qr_files:
            if os.path.exists(f):
                # 使用 HTML 渲染图片以支持响应式 (max-width + width: 100%)
                try:
                    import base64
                    with open(f, "rb") as img_file:
                        b64_data = base64.b64encode(img_file.read()).decode()
                    
                    # 简单的文件扩展名判断
                    ext = f.split('.')[-1].lower()
                    mime_type = "image/png" if "png" in ext else "image/jpeg"
                    
                    st.markdown(
                        f"""
                        <div style="text-align: center;">
                            <img src="data:{mime_type};base64,{b64_data}" 
                                 style="max-width: 250px; width: 100%; height: auto; border-radius: 10px; box-shadow: 0 4px 6px rgba(0,0,0,0.1);">
                            <p style="color: #666; font-size: 0.9em; margin-top: 8px;">扫码进群交流</p>
                        </div>
                        """, 
                        unsafe_allow_html=True
                    )
                    found_qr = True
                    break
                except Exception as e:
                    # 如果HTML渲染失败，回退到普通显示
                    st.image(f, caption="扫码进群交流")
                    found_qr = True
                    break
        
        if not found_qr:
            st.info("📷 (请在项目根目录添加 wechat_qr.jpg 以显示二维码)")
            
    with c2:
        st.markdown("#### 👥 群交流入口")
        st.code("Code_Mvp", language="text")
        st.markdown("""
        **进群说明：**
        1. 使用微信扫码
        2. 申请加入交流群
        3. 备注验证信息：**"网格"**
        """)
        st.caption("欢迎进群交流策略与实盘思路。")

show_contact_card()
