import streamlit as st
import pandas as pd
import sys
import os
import math

# Ensure we can import from core
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from core.database import init_db, ETFMeta, MarketQuote
from core.strategy import StrategyAnalyzer
from core.navbar import render_sidebar_nav

# Page Config
st.set_page_config(
    page_title="Portfolio Calculator",
    page_icon="🧮",
    layout="wide"
)

# Render Custom Sidebar
render_sidebar_nav()

# --- Initialization ---
@st.cache_resource
def get_db_session():
    SessionLocal = init_db()
    return SessionLocal()

session = get_db_session()
analyzer = StrategyAnalyzer()

st.title("🧮 投资组合分配计算器")
st.markdown("""
根据 ETF 的权重和当前建议仓位，计算最优的资金分配方案。ETF 按照 100 股为最小购买单位。
""")

# --- Input Section ---
col_input, col_risk = st.columns([1, 1])
with col_input:
    total_investment = st.number_input("总投资金额 (元)", value=1000000, step=10000)

with col_risk:
    risk_mode = st.selectbox(
        "风险偏好模式", 
        ["🛡️ 稳健模式 (Conservative)", "🚀 激进模式 (Aggressive)"],
        index=0,
        help="""
        **稳健模式**: 严格控制仓位，适合反脆弱体系，最大总仓位通常不超过 50%。
        **激进模式**: 针对低估标的放大仓位 (1.5x - 2.0x)，适合市场低位或高风险偏好用户。
        """
    )
    
if st.button("计算分配", type="primary"):
    st.session_state['run_calculation'] = True

# --- Data Preparation ---
# Load all ETFs and latest data
# This part is similar to Home.py but we need it for calculation
# Optimized: Fetch all needed data
etfs = session.query(ETFMeta).all()
all_quotes_df = pd.read_sql(session.query(MarketQuote).statement, session.bind)

if all_quotes_df.empty:
    st.warning("无数据，请先抓取数据。")
    st.stop()

all_quotes_df['trade_date'] = pd.to_datetime(all_quotes_df['trade_date'])

# --- Selection & Filtering Logic ---
st.divider()
st.subheader("🎯 标的筛选")

# 1. Prepare data for filters (Pre-calculate status for all ETFs to enable filtering)
# We need a quick loop to determine status tags for each ETF
etf_status_map = {} # code -> {tags: [], category: str}

for etf in etfs:
    tags = set()
    tags.add(etf.category) # '宽基', '行业', '策略'
    if etf.sub_category:
        tags.add(etf.sub_category)
        if "跨境" in etf.sub_category or "美股" in etf.sub_category or "港股" in etf.sub_category:
            tags.add("跨境")
    
    # Check Market Status
    etf_quotes = all_quotes_df[all_quotes_df['ts_code'] == etf.ts_code].sort_values('trade_date')
    if not etf_quotes.empty:
        history = etf_quotes.set_index('trade_date')
        
        # Volatility Tag
        vol = analyzer.calculate_volatility(history)
        if vol < 0.15: tags.add("低波动")
        
        # Trend Tag
        trend = analyzer.determine_trend(history)
        if trend.value == "BULL": tags.add("多头趋势")
        
        # Valuation Tag (Quick check)
        # Simplify for filter speed, detailed calc is later
        # We check latest percentile if available
        q = etf_quotes.iloc[-1]
        pct = None
        if etf.is_cyclical:
             # Try PB
             if pd.notna(q.pb_percentile): pct = float(q.pb_percentile)
        else:
             if pd.notna(q.pe_percentile): pct = float(q.pe_percentile)
             elif pd.notna(q.pe_ttm): # Fallback calc
                 pe_hist = history['pe_ttm'].dropna()
                 if len(pe_hist) > 0:
                     pct = (pe_hist < q.pe_ttm).mean() * 100
        
        if pct is not None:
            if pct < 10: tags.add("极度低估")
            if pct < 30: tags.add("低估")
            
    etf_status_map[etf.ts_code] = tags

# 2. Filter Buttons (Pills/Chips)
filter_cols = st.columns(8)
all_etf_options = [f"{etf.ts_code} | {etf.name}" for etf in etfs]

# Initialize selection in session state if not present
if "selected_etfs" not in st.session_state:
    st.session_state.selected_etfs = all_etf_options

def select_by_tag(tag):
    if tag == "全选":
        st.session_state.selected_etfs = all_etf_options
    elif tag == "清空":
        st.session_state.selected_etfs = []
    else:
        # Filter ETFs that have this tag
        matching = []
        for etf in etfs:
            if tag in etf_status_map.get(etf.ts_code, set()):
                matching.append(f"{etf.ts_code} | {etf.name}")
        st.session_state.selected_etfs = matching

# Quick Filter Buttons
st.write("快速筛选:")
c1, c2, c3, c4, c5, c6, c7, c8 = st.columns(8)
if c1.button("✅ 全选"): select_by_tag("全选")
if c2.button("🧹 清空"): select_by_tag("清空")
if c3.button("🌏 跨境"): select_by_tag("跨境") # Replaced Extreme Undervalued
if c4.button("📉 低估"): select_by_tag("低估")
if c5.button("📈 多头趋势"): select_by_tag("多头趋势")
if c6.button("🛡️ 宽基"): select_by_tag("宽基")
if c7.button("🏭 行业"): select_by_tag("行业")
if c8.button("🌊 低波动"): select_by_tag("低波动")

# 3. Multiselect
selected_options = st.multiselect(
    "请选择要配置的 ETF:",
    options=all_etf_options,
    key="selected_etfs",
    help="你可以手动增减，也可以点击上方按钮批量选择"
)

if not selected_options:
    st.warning("请至少选择一个 ETF 进行计算。")
    st.stop()

# Filter etfs list based on selection
selected_codes = [opt.split(" | ")[0] for opt in selected_options]
etfs = [etf for etf in etfs if etf.ts_code in selected_codes]


# --- Calculation Logic ---
# 1. Calculate Status for each ETF
etf_data = []
for etf in etfs:
    etf_quotes = all_quotes_df[all_quotes_df['ts_code'] == etf.ts_code].sort_values('trade_date')
    
    if not etf_quotes.empty:
        quote = etf_quotes.iloc[-1]
        history = etf_quotes.set_index('trade_date')
        
        # Metrics
        vol = analyzer.calculate_volatility(history)
        if vol is None: vol = 0.0
        
        # Determine Valuation Rank (PE or PB)
        val_rank = None
        is_cyclical = (etf.is_cyclical == 1)
        current_pb_rank = None
        
        # Helper to find last valid value
        def get_last_valid(series):
            valid = series.dropna()
            return valid.iloc[-1] if not valid.empty else None

        if is_cyclical:
            # Try PB first
            if 'pb_percentile' in history.columns:
                last_pb_pct = get_last_valid(history['pb_percentile'])
                if last_pb_pct is not None:
                    val_rank = float(last_pb_pct)
                    current_pb_rank = val_rank
        else:
            # Try PE first
            if 'pe_percentile' in history.columns:
                last_pe_pct = get_last_valid(history['pe_percentile'])
                if last_pe_pct is not None:
                    val_rank = float(last_pe_pct)
            
            # Fallback to PE Calculation if missing
            if val_rank is None and pd.notna(quote.pe_ttm):
                pe_history = history['pe_ttm'].dropna().tolist()
                val_rank = analyzer.calculate_pe_percentile(quote.pe_ttm, pe_history)
            
        current_price = quote.close if pd.notna(quote.close) else 0.0
        
        # Grid Params
        # Pass correct parameters for cyclical/non-cyclical
        params = analyzer.analyze_grid_params(
            df=history,
            current_pe_percentile=val_rank if not is_cyclical else None,
            is_cyclical=is_cyclical,
            current_pb_percentile=current_pb_rank
        )
        
        # Apply Risk Mode Multiplier
        rec_pos = params.recommended_position
        if "Aggressive" in risk_mode:
            # Only amplify if undervalued
            is_undervalued = False
            if params.status and ("极度低估" in params.status or "低估" in params.status):
                is_undervalued = True
            
            # Aggressive Multiplier Logic (Super Boost)
            # We want to push the total exposure towards 90%-100%
            if is_undervalued:
                # If undervalued, we want to buy almost full allocation for this asset
                # Base rec_pos might be 0.4-0.6. We multiply by 2.5 to hit ~1.0+
                rec_pos = rec_pos * 2.5 
            else:
                # Even for normal assets, we want to hold more in aggressive mode
                rec_pos = rec_pos * 1.5 
        
        # Cap individual position at 100% (cannot buy more than allocated budget for this asset)
        rec_pos = min(1.0, rec_pos)
                
        # Weight Score: Use the configured Max Weight from Database (etf_list.csv)
        # instead of hardcoded category heuristic
        weight_score = etf.max_weight if etf.max_weight is not None else 0.01
        
        etf_data.append({
            "code": etf.ts_code,
            "name": etf.name,
            "category": etf.category,
            "sub_category": etf.sub_category,
            "price": current_price,
            "pe_rank": val_rank,
            "volatility": vol,
            "rec_pos": rec_pos,
            "grid_spacing": params.grid_spacing,
            "max_drawdown": params.max_drawdown,
            "weight_score": weight_score
        })

df = pd.DataFrame(etf_data)

if df.empty:
    st.warning("无法生成分析数据。")
    st.stop()

# 2. Normalize Weights
total_score = df['weight_score'].sum()
df['weight'] = df['weight_score'] / total_score

# 3. Calculate Allocations
# Allocated Amount = Total * Weight * Rec_Pos
df['target_amt'] = total_investment * df['weight'] * df['rec_pos']

# Global Position Cap Check (Optional but recommended for Aggressive Mode)
# If total allocation > 100%, scale down (though with current logic it's unlikely unless weights sum > 1)
# But let's be safe.
current_total_allocation_ratio = (df['weight'] * df['rec_pos']).sum()
if current_total_allocation_ratio > 1.0:
    scale_factor = 0.95 / current_total_allocation_ratio
    df['target_amt'] = df['target_amt'] * scale_factor
    st.info(f"⚠️ 总仓位超过上限，已自动缩放至 95% (缩放系数: {scale_factor:.2f})")

# Buy Shares (Floor to 100)
df['buy_shares'] = (df['target_amt'] / df['price'] // 100) * 100
# Calculate Full Position Shares (Max Shares if rec_pos were 100%)
# Logic: full_shares = buy_shares / rec_pos (if rec_pos > 0)
df['max_shares'] = df.apply(lambda x: (x['buy_shares'] / x['rec_pos']) if x['rec_pos'] > 0 else 0, axis=1)
# Round to nearest 100
df['max_shares'] = (df['max_shares'] // 100) * 100
df['actual_amt'] = df['buy_shares'] * df['price']

# Add Link to Strategy Page
# Streamlit pages route: 1_strategy.py -> /strategy
# We use relative path
df['detail_url'] = df['code'].apply(lambda c: f"/strategy?code={c}")

# Grid Trade Shares
# Assumption: Grid Capital = Total * Weight * (1 - Rec_Pos)
# Num Grids = Max Drawdown / Grid Spacing
# Shares per Grid = Grid Capital / Num Grids / Price
df['grid_capital'] = total_investment * df['weight'] * (1 - df['rec_pos'])

# Calculate grids based on drawdown, but enforce a minimum safety buffer
# Even if price is at bottom, assume at least 5 grids worth of potential drop for safety
df['num_grids'] = (df['max_drawdown'] / df['grid_spacing']).fillna(0).astype(int)
df['num_grids'] = df['num_grids'].apply(lambda x: max(5, x))

def calc_grid_shares(row):
    # Avoid division by zero
    if row['num_grids'] <= 0 or row['price'] <= 0 or row['grid_capital'] <= 0:
        return 0
    return (row['grid_capital'] / row['num_grids'] / row['price'] // 100) * 100

df['grid_shares'] = df.apply(calc_grid_shares, axis=1)


# --- Display ---

# Summary Metrics
total_allocated = df['actual_amt'].sum()
remaining = total_investment - total_allocated
avg_pos = total_allocated / total_investment if total_investment > 0 else 0

st.container(border=True).markdown(f"""
#### 投资组合摘要
根据 ETF 权重和当前建议仓位计算

| 已分配金额 | 剩余金额 | 总仓位 | ETF 数量 |
| :--- | :--- | :--- | :--- |
| **¥{total_allocated:,.2f}** | **¥{remaining:,.2f}** | **{avg_pos*100:.1f}%** | **{len(df)}** |
""")

# Category Tabs
categories = ["全部"] + sorted(df['category'].unique().tolist())
# Map category to sub-categories if needed, but let's stick to main categories for tabs
# Or use "Broad", "Tech", "Consumer" etc. as in screenshot. 
# The screenshot has custom tags. Let's use our data's 'category' first.
# User screenshot tags: "全部", "宽基指数", "科技成长", "消费升级"... 
# These map to our 'sub_category' mostly.

# Let's create a radio for filtering
selected_tab = st.radio("分类筛选", categories, horizontal=True)

# Filter
if selected_tab == "全部":
    display_df = df
else:
    display_df = df[df['category'] == selected_tab]

# Table Display
# We'll create a custom dataframe for display
show_df = display_df.copy()

# Fix Display: Multiply by 100 for column_config formats
# Streamlit column_config format "%.1f%%" expects 2.5 for 2.5%, not 0.025
show_df['weight_scaled'] = show_df['weight'] * 100
show_df['rec_pos_scaled'] = show_df['rec_pos'] * 100
show_df['grid_spacing_scaled'] = show_df['grid_spacing'] * 100

show_df['weight_display'] = show_df['weight'].apply(lambda x: f"{x*100:.1f}%")
show_df['rec_pos_display'] = show_df['rec_pos'].apply(lambda x: f"{x*100:.0f}%")
show_df['grid_spacing_display'] = show_df['grid_spacing'].apply(lambda x: f"{x*100:.1f}%")
show_df['actual_amt_display'] = show_df['actual_amt'].apply(lambda x: f"¥{x:,.0f}")

# Styling Rec Pos: Bold if > 0
def highlight_pos(val):
    v = float(val.strip('%'))
    color = 'red' if v < 20 else 'green' if v > 80 else 'orange'
    return f'color: {color}'

# Render Table
st.dataframe(
    show_df[[
        'name', 'code', 'category', 'price', 'weight_scaled', 
        'rec_pos_scaled', 'grid_spacing_scaled', 'grid_shares', 'buy_shares', 'max_shares', 'actual_amt', 'detail_url'
    ]],
    column_config={
        "name": "ETF名称",
        "code": "代码",
        "category": "类别",
        "price": st.column_config.NumberColumn("当前价格", format="¥%.3f"),
        "weight_scaled": st.column_config.ProgressColumn(
            "权重", 
            format="%.1f%%", 
            min_value=0, 
            max_value=5, # 5% max for visual scaling
        ), 
        "rec_pos_scaled": st.column_config.NumberColumn("建议仓位", format="%.0f%%"),
        "grid_spacing_scaled": st.column_config.NumberColumn("网格间隔", format="%.1f%%"),
        "grid_shares": st.column_config.NumberColumn("网格交易股数", format="%.0f"),
        "buy_shares": st.column_config.NumberColumn("底仓股数", format="%.0f"),
        "max_shares": st.column_config.NumberColumn("满仓股数", format="%.0f", help="若将该标的买到 100% 仓位所需的总股数 (底仓 / 建议仓位)"),
        "actual_amt": st.column_config.NumberColumn("实际金额", format="¥%.1f"),
        "detail_url": st.column_config.LinkColumn(
            "详情",
            help="点击跳转到策略分析页",
            validate="^/", # Validate internal link
            display_text="➡️ 分析"
        )
    },
    hide_index=True,
    use_container_width=True,
    height=800
)

# Export
# Rename columns for export
export_df = show_df.copy()
export_cols = {
    'name': '名称',
    'code': '代码',
    'category': '类别',
    'sub_category': '子类别',
    'price': '当前价格',
    'weight': '配置权重',
    'rec_pos': '建议仓位',
    'buy_shares': '底仓股数',
    'max_shares': '满仓股数',
    'grid_shares': '网格单笔股数',
    'grid_spacing': '网格间距',
    'actual_amt': '实际分配金额',
    'max_drawdown': '预设最大回撤',
    'volatility': '波动率'
}

# Select and rename columns that exist in the dataframe
cols_to_export = [c for c in export_cols.keys() if c in export_df.columns]
export_df = export_df[cols_to_export].rename(columns=export_cols)

csv = export_df.to_csv(index=False).encode('utf-8-sig') # use utf-8-sig for Excel compatibility
st.download_button(
    "📥 导出分配方案 (CSV)",
    csv,
    "portfolio_allocation.csv",
    "text/csv",
    key='download-csv'
)
