import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from datetime import datetime, timedelta
import sys
import os

# Ensure we can import from core
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from core.database import init_db, ETFMeta, MarketQuote, ETFPortfolio
from core.strategy import StrategyAnalyzer, GridParams
from core.navbar import render_sidebar_nav
from core.update_manager import UpdateManager

# Page Config
st.set_page_config(
    page_title="Strategy Analysis",
    page_icon="🚀",
    layout="wide"
)

# Render Custom Sidebar
render_sidebar_nav()

# Initialize Logic
@st.cache_resource
def get_db_session():
    SessionLocal = init_db()
    return SessionLocal()

session = get_db_session()
analyzer = StrategyAnalyzer()
update_manager = UpdateManager(cooldown_minutes=240) # 1 hour cooldown

# --- Sidebar & Selection ---
st.sidebar.header("标的选择")

# Load ETF List
etfs = session.query(ETFMeta).all()
etf_options = [f"{etf.ts_code} | {etf.name}" for etf in etfs]

# Handle Session State and URL Params
# 1. Initialize session state if not present
if 'strategy_etf_selector' not in st.session_state:
    st.session_state['strategy_etf_selector'] = etf_options[0]

# 2. Check Query Params (Deep Linking)
if "code" in st.query_params:
    qp_code = st.query_params["code"]
    # Find matching option by code
    match = next((opt for opt in etf_options if opt.startswith(qp_code)), None)
    
    # Only update if valid match AND different from current state
    # This logic allows deep linking to work, but we must be careful not to override manual selection.
    # To avoid locking, we will clear the query param after consuming it.
    if match and st.session_state['strategy_etf_selector'] != match:
         st.session_state['strategy_etf_selector'] = match

# 3. Define Callback to clear query params on manual change
def on_etf_change():
    # If user manually changes the selectbox, we should clear the 'code' query param
    # so that the logic above doesn't force it back on next rerun.
    if "code" in st.query_params:
        st.query_params.clear()

selected_option = st.sidebar.selectbox(
    "选择 ETF",
    etf_options,
    key="strategy_etf_selector", # Bi-directional sync with session_state
    on_change=on_etf_change
)

st.sidebar.divider()
st.sidebar.header("数据管理")
st.sidebar.info(f"上次更新: {update_manager.get_last_update_time()}")

if st.sidebar.button("🔄 更新今日数据 (Tushare)"):
    can_update, msg = update_manager.can_update()
    
    if not can_update:
        st.sidebar.warning(msg)
    else:
        with st.spinner("正在获取最新行情 (这可能需要几分钟)..."):
            try:
                update_manager.start_update()
                
                # Run the fetch script as a subprocess
                import subprocess
                # Use sys.executable to ensure we use the same python interpreter
                result = subprocess.run([sys.executable, "run_fetch.py"], capture_output=True, text=True)
                
                if result.returncode == 0:
                    update_manager.finish_update(success=True)
                    st.success("数据更新成功！")
                    st.cache_data.clear() # Clear cache
                    st.rerun()
                else:
                    update_manager.finish_update(success=False)
                    st.error(f"更新失败:\n{result.stderr}")
                    # Also show stdout for debugging
                    st.expander("详细错误日志").text(result.stdout)
                    
            except Exception as e:
                update_manager.finish_update(success=False)
                st.error(f"执行出错: {e}")

if not selected_option:
    st.warning("请选择一个 ETF 进行分析")
    st.stop()

code = selected_option.split(" | ")[0]
name = selected_option.split(" | ")[1]
etf_meta = next((e for e in etfs if e.ts_code == code), None)

# --- Data Fetching ---
# Fetch last 5 years of data (increased from 2 to ensure enough history for 200-day volatility)
end_date = datetime.now()
start_date = end_date - timedelta(days=365*5)

quotes = session.query(MarketQuote).filter(
    MarketQuote.ts_code == code,
    MarketQuote.trade_date >= start_date.date()
).order_by(MarketQuote.trade_date).all()

if not quotes:
    st.error(f"暂无 {name} ({code}) 的历史数据，请检查数据源。")
    st.stop()

# Convert to DataFrame
data = []
for q in quotes:
    data.append({
        "trade_date": q.trade_date,
        "close": q.close,
        "pe_ttm": q.pe_ttm
    })
df = pd.DataFrame(data)
df['trade_date'] = pd.to_datetime(df['trade_date'])
df.set_index('trade_date', inplace=True)

# --- Analysis Calculations ---
current_price = df['close'].iloc[-1]
volatility = analyzer.calculate_volatility(df) # defaults to window=200
vol_type = analyzer.analyze_volatility_type(volatility)
grid_range_limits = analyzer.calculate_grid_range(df)
pe_history = df['pe_ttm'].dropna().tolist()

# 1. Try to get PE Percentile from the latest quote (Lixinger Data)
# Search backwards for the latest valid record (handle case where Tushare updated today but Lixinger data is T-1)
valid_percentile_quote = next(
    (q for q in reversed(quotes) if q.pe_percentile is not None), 
    None
)
valid_pb_percentile_quote = next(
    (q for q in reversed(quotes) if q.pb_percentile is not None), 
    None
)

pe_percentile = None
pb_percentile = None

# 0. Check if this ETF should have valuation data
if etf_meta.lxr_code == 'NONE':
    pe_percentile = None
    pb_percentile = None
# 1. Try Lixinger imported percentile first
else:
    if valid_percentile_quote:
         pe_percentile = float(valid_percentile_quote.pe_percentile)
    else:
         # Try to find ANY valid percentile in history if latest is missing
         last_valid_pe_quote = next((q for q in reversed(quotes) if q.pe_percentile is not None), None)
         if last_valid_pe_quote:
             pe_percentile = float(last_valid_pe_quote.pe_percentile)

    if valid_pb_percentile_quote:
         pb_percentile = float(valid_pb_percentile_quote.pb_percentile)
    else:
         # Try to find ANY valid percentile in history if latest is missing
         last_valid_pb_quote = next((q for q in reversed(quotes) if q.pb_percentile is not None), None)
         if last_valid_pb_quote:
             pb_percentile = float(last_valid_pb_quote.pb_percentile)
    
    # If still None, Fallback to calculation if not in DB
    if pe_percentile is None:
         valid_pe_ttm_quote = next(
            (q for q in reversed(quotes) if q.pe_ttm is not None),
            None
         )
         current_pe = valid_pe_ttm_quote.pe_ttm if valid_pe_ttm_quote else None
         pe_percentile = analyzer.calculate_pe_percentile(current_pe, pe_history)

# Calculate Grid Params
# Do NOT default to 50.0 anymore. Pass None so analyzer knows data is missing.
calc_pe_rank = pe_percentile
calc_pb_rank = pb_percentile

# Use the explicit is_cyclical flag from DB (0 or 1)
is_cyclical_asset = (etf_meta.is_cyclical == 1)

grid_params = analyzer.analyze_grid_params(
    df=df,
    current_pe_percentile=calc_pe_rank,
    is_cyclical=is_cyclical_asset,
    current_pb_percentile=calc_pb_rank
)

# --- Sidebar Data Info ---
# Show data dates in sidebar under "Data Management"
kline_date_str = df.index[-1].strftime('%Y-%m-%d')
val_date_str = "无数据"

if is_cyclical_asset:
    if valid_pb_percentile_quote:
        val_date_str = valid_pb_percentile_quote.trade_date.strftime('%Y-%m-%d')
    else:
        # 尝试查找最近的有效数据日期
        last_valid_pb = next((q for q in reversed(quotes) if q.pb_percentile is not None), None)
        if last_valid_pb:
            val_date_str = last_valid_pb.trade_date.strftime('%Y-%m-%d')
else:
    if valid_percentile_quote:
        val_date_str = valid_percentile_quote.trade_date.strftime('%Y-%m-%d')
    else:
        # 尝试查找最近的有效数据日期
        last_valid_pe = next((q for q in reversed(quotes) if q.pe_percentile is not None), None)
        if last_valid_pe:
            val_date_str = last_valid_pe.trade_date.strftime('%Y-%m-%d')

st.sidebar.info(f"""
**当前数据日期**
*   📉 K线: `{kline_date_str}`
*   📊 估值: `{val_date_str}`
""")

# --- UI Layout ---

st.title(f"🛠️ 标的: {name} ({code})")
st.caption(f"Category: {etf_meta.category} | Sub: {etf_meta.sub_category}")

# 1. Top Metrics Cards
c1, c2, c3, c4 = st.columns(4)
last_date_str = df.index[-1].strftime('%Y-%m-%d')

# Calculate Price Change
if len(df) >= 2:
    prev_close = df['close'].iloc[-2]
    change = current_price - prev_close
    pct_change = (change / prev_close) * 100
    # Format: +Value (+Pct%) Date: YYYY-MM-DD
    # delta_color="inverse" makes Positive RED, Negative GREEN (Chinese Standard)
    delta_str = f"{change:+.3f} ({pct_change:+.2f}%)  Date: {last_date_str}"
else:
    delta_str = f"Date: {last_date_str}"

c1.metric("当前价格", f"{current_price:.3f}", delta=delta_str, delta_color="inverse")
c2.metric("年化波动率 (200日)", f"{volatility*100:.1f}%", help=vol_type)
c3.metric("网格间距", f"{grid_params.grid_spacing*100:.1f}%")
c4.metric("建议底仓", f"{grid_params.recommended_position*100:.0f}%", delta=None, help=grid_params.status)

# Grid Range Info (New)
c5, c6, c7, c8 = st.columns(4)
c5.metric("网格上限 (Pressure)", f"{grid_range_limits['upper']:.3f}")
c6.metric("网格下限 (Support)", f"{grid_range_limits['lower']:.3f}")
range_pct = (grid_range_limits['upper'] - grid_range_limits['lower']) / grid_range_limits['lower'] * 100 if grid_range_limits['lower'] > 0 else 0
c7.metric("区间幅度", f"{range_pct:.1f}%")

current_pos_in_range = (current_price - grid_range_limits['lower']) / (grid_range_limits['upper'] - grid_range_limits['lower']) * 100 if grid_range_limits['upper'] > grid_range_limits['lower'] else 50

# Position Status Logic
pos_status = "中性区"
pos_color = "off" # grey
if current_pos_in_range < 20:
    pos_status = "🟢 底部机会"
    pos_color = "normal" # green (inverse logic for price usually, but here green is good/safe)
elif current_pos_in_range > 80:
    pos_status = "🔴 高位风险"
    pos_color = "inverse" # red
    
c8.metric(
    "当前位置分位", 
    f"{current_pos_in_range:.1f}%", 
    delta=pos_status, 
    delta_color=pos_color,
    help="表示当前价格在网格区间（下限至上限）中的相对位置。\n0% = 刚好在下限\n100% = 刚好在上限\n\n注意：这与'预计极限跌幅'不同，后者是衡量从当前价格跌到下限的亏损幅度。"
)

st.divider()

# 2. Main Visuals (Price Trend + Vertical Water Level)
col_chart, col_water = st.columns([3, 1])

with col_chart:
    st.subheader("价格走势与网格区间")
    fig_price = go.Figure()
    fig_price.add_trace(go.Scatter(x=df.index, y=df['close'], mode='lines', name='Price'))
    
    # Add Range Lines if they exist in logic (visualization of static range)
    fig_price.add_hline(y=grid_range_limits['upper'], line_dash="dash", line_color="red", annotation_text="Upper Limit")
    fig_price.add_hline(y=grid_range_limits['lower'], line_dash="dash", line_color="green", annotation_text="Lower Limit")
    
    fig_price.update_layout(height=400, margin=dict(l=0, r=0, t=30, b=0))
    st.plotly_chart(fig_price, use_container_width=True)

with col_water:
    st.subheader("估值水位")
    
    # Determine which percentile to show based on asset class
    display_percentile = pe_percentile
    display_label = "PE-TTM 分位点"
    
    if is_cyclical_asset and pb_percentile is not None:
        display_percentile = pb_percentile
        display_label = "PB 分位点 (周期行业)"
    
    if display_percentile is None:
        st.info("此标的无估值数据")
        # Optional: Show a grey placeholder or nothing
        st.markdown(
            """
            <div style="
                background-color: #f0f0f0; 
                border-radius: 10px; 
                height: 300px; 
                display: flex; 
                align-items: center; 
                justify_content: center; 
                color: #888;">
                暂无估值数据
            </div>
            """, 
            unsafe_allow_html=True
        )
    else:
        # Create Gauge Chart
        fig_gauge = go.Figure(go.Indicator(
            mode = "gauge+number",
            value = display_percentile,
            title = {'text': display_label},
            gauge = {
                'axis': {'range': [0, 100]},
                'bar': {'color': "darkblue"},
                'steps': [
                    {'range': [0, 20], 'color': "lightgreen"},
                    {'range': [20, 80], 'color': "lightgray"},
                    {'range': [80, 100], 'color': "salmon"}
                ],
                'threshold': {
                    'line': {'color': "red", 'width': 4},
                    'thickness': 0.75,
                    'value': display_percentile
                }
            }
        ))
        
        fig_gauge.update_layout(height=350, margin=dict(l=20, r=20, t=50, b=20))
        st.plotly_chart(fig_gauge, use_container_width=True)
        
        # Valuation Assessment Text
        if display_percentile < 20:
            assessment = "低估 (Undervalued)"
            color = "green"
        elif display_percentile > 80:
            assessment = "高估 (Overvalued)"
            color = "red"
        else:
            assessment = "合理 (Fair Value)"
            color = "gray"
            
        st.markdown(f"<h4 style='text-align: center; color: {color}'>{assessment}</h4>", unsafe_allow_html=True)

st.divider()

# 3. ETF Characteristics
st.subheader("ETF 特性分析")
char_cols = st.columns(4)

with char_cols[0]:
    st.info(f"**类别**\n\n{etf_meta.category}")
with char_cols[1]:
    # Display Max Weight from Configuration
    weight_val = etf_meta.max_weight * 100 if etf_meta.max_weight else 0.0
    st.success(f"**建议权重**\n\n{weight_val:.1f}%")
with char_cols[2]:
    st.warning(f"**波动类型**\n\n{vol_type}")
with char_cols[3]:
    # Stress Test Calculation (Extreme Loss)
    stress_price = grid_range_limits['lower']
    stress_loss_pct = 0.0
    
    if current_price > 0 and stress_price > 0:
        loss_bottom_pct = (stress_price / current_price - 1)
        avg_grid_cost = (current_price + stress_price) / 2
        loss_grid_pct = (stress_price / avg_grid_cost - 1)
        
        bottom_ratio = grid_params.recommended_position
        grid_ratio = 1.0 - bottom_ratio
        
        stress_loss_pct = (bottom_ratio * loss_bottom_pct + grid_ratio * loss_grid_pct) * 100

    st.error(f"**极限浮亏 (压力测试)**\n\n{stress_loss_pct:.1f}%")

# 4. Volatility Analysis & Description (Removed as per user request)

st.divider()

# 5. Capital Allocation Calculator
st.subheader("💰 资金分配计算器")

cal_col1, cal_col2 = st.columns(2)
with cal_col1:
    investment = st.number_input("计划投入资金 (元)", value=50000, step=10000)
    user_grid_spacing = st.number_input("设定网格间距 (%)", value=float(grid_params.grid_spacing*100), step=0.1) / 100.0
    user_max_drawdown = st.number_input(
        "预设极限跌幅 (%)", 
        value=float(grid_params.max_drawdown*100), 
        step=1.0,
        help="默认值基于当前价格距离历史强支撑位（加权历史低点）的幅度计算。"
    ) / 100.0

with cal_col2:
    # Calculation
    num_grids = int(user_max_drawdown / user_grid_spacing) if user_grid_spacing > 0 else 0
    # Bottom Position Amount
    bottom_pos_amt = investment * grid_params.recommended_position
    # Remaining for Grids
    grid_capital = investment - bottom_pos_amt
    per_grid_amt = grid_capital / num_grids if num_grids > 0 else 0
    
    st.markdown(f"""
    #### 计算结果
    - **建议底仓**: {grid_params.recommended_position*100:.0f}% (¥{bottom_pos_amt:,.0f})
    - **网格资金**: {100 - grid_params.recommended_position*100:.0f}% (¥{grid_capital:,.0f})
    - **预计格数**: {num_grids} 格
    - **单格资金**: ¥{per_grid_amt:,.0f}
    - **极限浮亏**: ¥{investment * stress_loss_pct / 100.0:,.0f}
    """)
    
    if num_grids < 5:
        st.warning("格数过少，建议减小网格间距或增加预设跌幅。")
    elif num_grids > 50:
        st.warning("格数过多，资金利用率可能降低，建议增大网格间距。")