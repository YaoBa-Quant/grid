import streamlit as st
import pandas as pd
import sys
import os

# Ensure we can import from core
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from core.database import init_db, ETFMeta, MarketQuote
from core.strategy import StrategyAnalyzer
from core.navbar import render_sidebar_nav

# Page Config
st.set_page_config(
    page_title="大鸡腿ETF网格交易看板 - 在别人贪婪时恐惧，在别人恐惧时贪婪。 —— 系统的每一个信号，都是这句话的量化实践。",
    page_icon="📈",
    layout="wide"
)

# Render Custom Sidebar
render_sidebar_nav()

# --- Helper Functions ---
def render_trend_icon(trend):
    if trend == "BULL": return "🔴"
    if trend == "BEAR": return "⚪"
    return "⚪"

def render_valuation_bar(percentile):
    color = "green" if percentile < 20 else "red" if percentile > 80 else "orange"
    return f"""
    <div style="background-color: #eee; border-radius: 5px; width: 100%; height: 10px;">
        <div style="background-color: {color}; width: {percentile}%; height: 100%; border-radius: 5px;"></div>
    </div>
    <div style="font-size: 0.8em; color: gray; text-align: right;">{percentile:.1f}%</div>
    """

# --- Initialization ---
@st.cache_resource
def get_db_session():
    SessionLocal = init_db()
    return SessionLocal()

session = get_db_session()
analyzer = StrategyAnalyzer()

st.title("📈 大鸡腿ETF网格交易看板")
st.caption("在别人贪婪时恐惧，在别人恐惧时贪婪。 —— 系统的每一个信号，都是这句话的量化实践。")

st.markdown(
    """
    <style>
    .dashboard-card {
        display: block;
        text-decoration: none;
        border-radius: 14px;
        padding: 1px;
        min-height: 110px;
        box-shadow: 0 8px 20px rgba(15, 23, 42, 0.12);
        transition: transform 0.2s ease, box-shadow 0.2s ease;
    }
    .dashboard-card:hover {
        transform: translateY(-3px);
        box-shadow: 0 14px 28px rgba(15, 23, 42, 0.18);
    }
    .dashboard-card-inner {
        border-radius: 13px;
        padding: 16px 18px;
        color: #ffffff;
        min-height: 108px;
    }
    .dashboard-card-tag {
        font-size: 0.68rem;
        font-weight: 700;
        letter-spacing: 0.08em;
        opacity: 0.9;
        margin-bottom: 10px;
    }
    .dashboard-card-title {
        font-size: 1.02rem;
        font-weight: 700;
        margin-bottom: 10px;
    }
    .dashboard-card-url {
        font-size: 0.78rem;
        opacity: 0.92;
        word-break: break-all;
    }
    .dashboard-card-blue .dashboard-card-inner {
        background: linear-gradient(135deg, #123d9b 0%, #1b57d6 55%, #2d77ff 100%);
    }
    .dashboard-card-teal .dashboard-card-inner {
        background: linear-gradient(135deg, #0f766e 0%, #14b8a6 55%, #38d7c4 100%);
    }
    .dashboard-card-purple .dashboard-card-inner {
        background: linear-gradient(135deg, #8b1fd4 0%, #c138d3 55%, #ec5ba7 100%);
    }
    .dashboard-card-orange .dashboard-card-inner {
        background: linear-gradient(135deg, #d97706 0%, #f08b22 55%, #f5a623 100%);
    }
    </style>
    """,
    unsafe_allow_html=True
)

dashboard_links = [
    {
        "url": "https://all-weather.dajitui.vip",
        "tag": "DAJITUI ALPHA",
        "title": "全天候量化看板",
        "card_class": "dashboard-card-blue",
    },
    {
        "url": "https://sr.dajitui.vip/",
        "tag": "DAJITUI SR",
        "title": "支撑压力位研究",
        "card_class": "dashboard-card-teal",
    },
    {
        "url": "https://momentum.dajitui.vip",
        "tag": "DAJITUI MOM",
        "title": "动量轮动看板",
        "card_class": "dashboard-card-purple",
    },
    {
        "url": "https://longhold.dajitui.vip/",
        "tag": "DAJITUI LOWVOL",
        "title": "低波长持看板",
        "card_class": "dashboard-card-orange",
    },
]

link_cols = st.columns(4)
for col, item in zip(link_cols, dashboard_links):
    with col:
        st.markdown(
            f"""
            <a href="{item['url']}" target="_blank" rel="noopener noreferrer" class="dashboard-card {item['card_class']}">
                <div class="dashboard-card-inner">
                    <div class="dashboard-card-tag">{item['tag']}</div>
                    <div class="dashboard-card-title">{item['title']}</div>
                    <div class="dashboard-card-url">{item['url']}</div>
                </div>
            </a>
            """,
            unsafe_allow_html=True
        )

st.divider()

# Fetch Data
etfs = session.query(ETFMeta).all()
# Convert to simple list for filters
categories = sorted(list(set([e.category for e in etfs if e.category])))

# Category Filter (Radio)
category_options = ["全部"] + categories
selected_category = st.radio("分类筛选", category_options, horizontal=True)
st.divider()

# --- Sidebar ---
st.sidebar.header("筛选条件")
view_mode = st.sidebar.radio("视图模式", ["📊 列表模式", "🃏 卡片模式"])

if st.sidebar.button("刷新数据", help="清除缓存并重新加载页面，用于显示最新抓取的数据"):
    st.cache_data.clear()
    st.rerun()

st.sidebar.divider()

# --- Contact Card (Sidebar Version) ---
def show_sidebar_contact():
    """
    显示侧边栏联系方式
    """
    import os
    import base64
    
    st.sidebar.markdown("### 🤝 交流与反馈")
    
    # 尝试加载二维码
    qr_files = ["wechat_qr.jpg", "wechat_qr.png", "qrcode.jpg", "qrcode.png"]
    found_qr = False
    
    for f in qr_files:
        if os.path.exists(f):
            try:
                with open(f, "rb") as img_file:
                    b64_data = base64.b64encode(img_file.read()).decode()
                
                ext = f.split('.')[-1].lower()
                mime_type = "image/png" if "png" in ext else "image/jpeg"
                
                st.sidebar.markdown(
                    f"""
                    <div style="text-align: center; margin-bottom: 10px;">
                        <img src="data:{mime_type};base64,{b64_data}" 
                             style="max-width: 200px; width: 100%; height: auto; border-radius: 8px; border: 1px solid #ddd;">
                        <p style="color: #666; font-size: 0.8em; margin-top: 5px;">扫码进群交流</p>
                    </div>
                    """, 
                    unsafe_allow_html=True
                )
                found_qr = True
                break
            except Exception:
                pass
    
    if not found_qr:
        st.sidebar.info("📷 (添加 wechat_qr.jpg 显示二维码)")
        
    st.sidebar.markdown("""
    **👨‍💻 作者微信**: `Code_Mvp`
    
    获取最新策略代码 · 探讨量化思路
    """)

show_sidebar_contact()

# --- Data Processing ---
# Load latest data for all ETFs
# In a real app, this should be optimized (batch query)
data = []
# Limit to last 300 days for calculation
quotes_query = session.query(MarketQuote).all() # This might be heavy if data grows, but okay for 50 ETFs
# Better: fetch latest quote for display, and history for metrics on demand?
# For the main table, we need trend and volatility.
# Let's iterate ETFs and fetch needed history.
# Optimization: Fetch all quotes into a DF and split?
# For now, let's keep it simple but maybe slow: iterate.
# actually, fetching all quotes into memory for 50 ETFs * 2 years is ~25k rows, totally fine for pandas.

all_quotes_df = pd.read_sql(session.query(MarketQuote).statement, session.bind)

if all_quotes_df.empty:
    st.warning("数据库为空，请先运行数据抓取脚本。")
    st.stop()

all_quotes_df['trade_date'] = pd.to_datetime(all_quotes_df['trade_date'])

for etf in etfs:
    etf_quotes = all_quotes_df[all_quotes_df['ts_code'] == etf.ts_code].sort_values('trade_date')
    
    if not etf_quotes.empty:
        quote = etf_quotes.iloc[-1]
        history = etf_quotes.set_index('trade_date')
        
        # Calculate Volatility
        vol = analyzer.calculate_volatility(history)
        if vol is None: vol = 0.0
        
        # Calculate Trend
        trend = analyzer.determine_trend(history)
        
        # Calculate Valuation Rank (PE or PB based on is_cyclical)
        val_rank = None 
        val_type = "PE"
        is_cyclical = (etf.is_cyclical == 1)

        # 0. Check if this ETF should have valuation data
        if etf.lxr_code == 'NONE':
            val_rank = None
        else:
            # Helper to find last valid value
            def get_last_valid(series):
                valid = series.dropna()
                return valid.iloc[-1] if not valid.empty else None

            # Determine if we should use PE or PB
            if is_cyclical:
                val_type = "PB"
                # Try Lixinger PB first (Look back in history, not just latest day)
                if 'pb_percentile' in history.columns:
                    last_pb_pct = get_last_valid(history['pb_percentile'])
                    if last_pb_pct is not None:
                        val_rank = float(last_pb_pct)
            else:
                val_type = "PE"
                # Try Lixinger PE first (Look back in history)
                if 'pe_percentile' in history.columns:
                    last_pe_pct = get_last_valid(history['pe_percentile'])
                    if last_pe_pct is not None:
                        val_rank = float(last_pe_pct)
                
                # Fallback to PE Calculation if Lixinger data is missing
                if val_rank is None and pd.notna(quote.pe_ttm):
                    pe_history = history['pe_ttm'].dropna().tolist()
                    val_rank = analyzer.calculate_pe_percentile(quote.pe_ttm, pe_history)
            
        # Calculate Grid Params
        # New signature requires df and current_pe_percentile
        # Do NOT default to 50.0. Pass None if missing.
        calc_pe_rank = val_rank if val_rank is not None and val_type == "PE" else None
        
        # If cyclical, we might want to pass pb_percentile to analyzer if needed, but for grid spacing logic, rank is rank.
        # StrategyAnalyzer.analyze_grid_params uses rank to adjust risk factor.
        # We need to make sure we pass the correct rank to the correct parameter if we want strict correctness,
        # but analyze_grid_params logic for risk_factor uses 'current_pe_percentile' genericly for valuation score.
        # Let's check StrategyAnalyzer signature. It has (current_pe_percentile, is_cyclical, current_pb_percentile).
        
        calc_pb_rank = val_rank if val_rank is not None and val_type == "PB" else None
        
        grid_params = analyzer.analyze_grid_params(
            df=history,
            current_pe_percentile=calc_pe_rank,
            is_cyclical=is_cyclical,
            current_pb_percentile=calc_pb_rank
        )

        # Fill missing valuation with 0 for cleaner UI display, but track validity for metrics
        has_val_data = True
        if val_rank is None:
            val_rank = 0.0 # Force to 0.0 for UI display consistency
            has_val_data = False
        
        # Calculate True Survival Stress Test (Same as Strategy Page)
        # 1. Retrieve Grid Limits directly (we need the actual lower price)
        # We now use the real lower limit calculated by the strategy, which is consistent with the Strategy Page
        real_lower_limit = grid_params.grid_lower_limit if hasattr(grid_params, 'grid_lower_limit') else quote.close * (1 - grid_params.max_drawdown)
        
        # 2. Calculate Portfolio Loss
        rec_pos_ratio = grid_params.recommended_position
        grid_capital_ratio = 1.0 - rec_pos_ratio
        
        # Loss from Bottom Position (fully invested at current price)
        loss_bottom_contribution = rec_pos_ratio * (real_lower_limit / quote.close - 1)
        
        # Loss from Grid Portion (invested gradually, avg cost approx (current + lower)/2)
        avg_grid_cost = (quote.close + real_lower_limit) / 2
        loss_grid_contribution = grid_capital_ratio * (real_lower_limit / avg_grid_cost - 1)
        
        # Total Estimated Loss %
        total_loss_pct = (loss_bottom_contribution + loss_grid_contribution) * 100

        data.append({
            "Code": etf.ts_code,
            "Name": etf.name,
            "Category": etf.category,
            "SubCategory": etf.sub_category,
            "Price": quote.close if pd.notna(quote.close) else 0.0,
            "Change": quote.pct_chg if pd.notna(quote.pct_chg) else 0.0,
            "PE": quote.pe_ttm if pd.notna(quote.pe_ttm) else 0.0,
            "Val_Rank": val_rank, # Can be None
            "Has_Val": has_val_data, # Track if valuation is real or filled
            "Val_Type": val_type, # PE or PB
            "Trend": trend.value,
            "Volatility": vol * 100,
            "Grid_Spacing": grid_params.grid_spacing * 100, # Convert to percentage
            "Rec_Pos": grid_params.recommended_position * 100,
            "Max_Loss": abs(total_loss_pct), # Show as positive number for progress bar
            "LastDate": quote.trade_date
        })

df = pd.DataFrame(data)

if df.empty:
    st.warning("没有处理到有效数据。")
else:
    # Filter Data
    filtered_df = df.copy()
    if selected_category != "全部":
        filtered_df = filtered_df[filtered_df['Category'] == selected_category]

    # Metrics Row
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("监控标的", f"{len(filtered_df)} 只")
    col2.metric("🔴 多头趋势", f"{len(filtered_df[filtered_df['Trend']=='BULL'])} 只")
    
    # Filter for valid valuation data for metrics to avoid counting 0.0 filler as undervalued
    undervalued_count = len(filtered_df[(filtered_df['Val_Rank'] < 20) & (filtered_df['Has_Val'] == True)])
    col3.metric("🟢 低估机会", f"{undervalued_count} 只")
    
    col4.metric("🔴 高估风险", f"{len(filtered_df[filtered_df['Val_Rank'] > 80])} 只")

    st.divider()

    # View Rendering
    if view_mode == "📊 列表模式":
        # Prepare display dataframe
        display_df = filtered_df.copy()
        
        # Format Change with Emoji for visual cue since st.dataframe doesn't support conditional color easily
        def format_change(val):
            if val > 0: return f"🔴 +{val:.2f}%"
            elif val < 0: return f"🟢 {val:.2f}%"
            return f"⚪ {val:.2f}%"
        
        display_df['Change_Fmt'] = display_df['Change'].apply(format_change)
        display_df['Trend_Icon'] = display_df['Trend'].apply(render_trend_icon)
        
        # Select columns for display
        show_df = display_df[['Code', 'Name', 'Category', 'Price', 'Change_Fmt', 'Trend_Icon', 'Val_Rank', 'Volatility', 'Grid_Spacing', 'Rec_Pos', 'Max_Loss']]
        
        # Add Link Column for navigation
        show_df['Link'] = show_df['Code'].apply(lambda x: f"strategy?code={x}")

        # Render Interactive Dataframe
        st.dataframe(
            show_df,
            column_config={
                "Code": st.column_config.TextColumn("代码"),
                "Name": st.column_config.TextColumn("名称"),
                "Category": st.column_config.TextColumn("分类"),
                "Price": st.column_config.NumberColumn("现价", format="%.3f"),
                "Change_Fmt": st.column_config.TextColumn("涨跌幅"),
                "Trend_Icon": st.column_config.TextColumn("趋势"),
                "Val_Rank": st.column_config.ProgressColumn(
                    "估值水位",
                    help="历史百分位",
                    format="%.1f%%",
                    min_value=0,
                    max_value=100,
                ),
                "Volatility": st.column_config.NumberColumn("波动率", format="%.1f%%"),
                "Grid_Spacing": st.column_config.NumberColumn("建议网格", format="%.2f%%", help="根据波动率和估值动态推荐的网格间距"),
                "Rec_Pos": st.column_config.NumberColumn("建议底仓", format="%.0f%%", help="根据价格位置和估值建议的初始底仓比例"),
                "Max_Loss": st.column_config.ProgressColumn(
                    "极限浮亏", 
                    help="若价格跌至网格下限的预计跌幅", 
                    format="%.1f%%", 
                    min_value=0, 
                    max_value=50 # Cap visualization at 50% loss
                ),
                "Link": st.column_config.LinkColumn(
                    "操作",
                    display_text="查看详情"
                )
            },
            use_container_width=True,
            hide_index=True,
            height=600
        )
        
    else: # Card Mode
        cols = st.columns(3)
        for i, row in filtered_df.iterrows():
            with cols[i % 3]:
                with st.container(border=True):
                    # Header: Name + Trend Icon + Text
                    trend_text = "多头" if row['Trend'] == 'BULL' else "空头" if row['Trend'] == 'BEAR' else "震荡"
                    trend_icon = render_trend_icon(row['Trend'])
                    st.markdown(f"#### {row['Name']} <span style='font-size:0.8em'>{trend_icon} ({trend_text})</span>", unsafe_allow_html=True)
                    st.caption(f"{row['Code']} | {row['Category']} - {row['SubCategory']}")
                    
                    # Metrics
                    c1, c2 = st.columns(2)
                    c1.metric("现价", f"{row['Price']:.3f}", f"{row['Change']:.2f}%")
                    c2.metric("极限浮亏", f"{row['Max_Loss']:.1f}%")
                    
                    # Valuation Bar (Custom HTML)
                    val_label = "PB水位" if row['Val_Type'] == 'PB' else "PE水位"
                    st.markdown(f"**{val_label}**:") # Bold label for better visibility
                    if pd.notna(row['Val_Rank']):
                        st.markdown(render_valuation_bar(row['Val_Rank']), unsafe_allow_html=True)
                    else:
                        st.markdown(
                            """
                            <div style="background-color: #eee; border-radius: 5px; width: 100%; height: 10px;"></div>
                            <div style="font-size: 0.8em; color: gray; text-align: right;">无估值数据</div>
                            """, 
                            unsafe_allow_html=True
                        )
                    
                    # 预先计算好 option string 方便赋值
                    option_str = f"{row['Code']} | {row['Name']}"
                    if st.button("查看详情", key=f"btn_{row['Code']}"):
                        st.session_state['strategy_etf_selector'] = option_str
                        try:
                            st.switch_page("pages/1_strategy.py")
                        except Exception as e:
                            st.error(f"无法跳转页面: {e}")
                            st.info("提示: 如果您刚刚修改了文件名，请尝试在终端重启 Streamlit 服务 (Ctrl+C 然后重新运行)。")
