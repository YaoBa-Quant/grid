import pandas as pd
import numpy as np
from typing import Dict, List, Optional
from dataclasses import dataclass
from .database import TrendSignal

@dataclass
class GridParams:
    grid_spacing: float          # 网格间距 (e.g., 0.02 for 2%)
    max_drawdown: float          # 预设极限跌幅 (e.g., 0.30 for 30%)
    risk_factor: float           # 风险系数 (0.8 - 1.5)
    recommended_position: float  # 建议底仓比例 (0.0 - 1.0)
    status: str                  # 策略状态描述
    grid_lower_limit: float = 0.0 # 网格下限 (真实计算值)
    grid_upper_limit: float = 0.0 # 网格上限 (真实计算值)

class StrategyAnalyzer:
    def __init__(self):
        pass
    
    def calculate_atr(self, df: pd.DataFrame, period: int = 20) -> pd.Series:
        """计算 ATR (平均真实波幅)"""
        high = df['close'] # 简化处理：如果没有 high/low，暂用 close 近似，或者假设波动
        low = df['close'] 
        close = df['close']
        
        # 实际 Tushare fund_daily 包含 high/low，这里假设数据完整
        # 如果只有收盘价，用 abs(close - prev_close) 近似 TR
        if 'high' in df.columns and 'low' in df.columns:
            tr1 = df['high'] - df['low']
            tr2 = abs(df['high'] - df['close'].shift(1))
            tr3 = abs(df['low'] - df['close'].shift(1))
            tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        else:
            tr = abs(df['close'] - df['close'].shift(1))
            
        return tr.rolling(window=period).mean()

    def calculate_volatility(self, df: pd.DataFrame, window: int = 200) -> float:
        """计算年化波动率"""
        if len(df) < window:
            # 如果数据不足200天，尝试使用较短的窗口，但至少需要30天
            if len(df) > 30:
                window = len(df)
            else:
                return 0.0
        
        # 使用简单收益率 (与旧系统一致)
        # Old system: daily_returns = df['close'].pct_change()
        daily_returns = df['close'].pct_change()
        
        # 年化波动率 = 日波动率 * sqrt(252)
        vol = daily_returns.rolling(window=window).std().iloc[-1] * np.sqrt(252)
        return float(vol)

    def calculate_grid_range(self, df: pd.DataFrame) -> Dict[str, float]:
        """
        计算网格总区间 (Upper/Lower Limits)
        逻辑参考旧系统：结合短期(200天)和长期(1000天)的极值
        H = 0.7 * High_200 + 0.3 * High_1000
        L = 0.7 * Low_200 + 0.3 * Low_1000
        """
        if df.empty:
            return {'upper': 0.0, 'lower': 0.0}
            
        close = df['close']
        data_days = len(df)
        
        # 动态调整窗口
        if data_days < 1000:
            high_window = min(200, int(data_days * 0.3))
            low_window = high_window
            high_long_window = min(600, int(data_days * 0.8)) # 如果不足1000天，取一个较长的折中值
            low_long_window = high_long_window
        else:
            high_window = 200
            low_window = 200
            high_long_window = 1000
            low_long_window = 1000
            
        high_short = close.rolling(window=high_window).max().iloc[-1]
        low_short = close.rolling(window=low_window).min().iloc[-1]
        high_long = close.rolling(window=high_long_window).max().iloc[-1]
        low_long = close.rolling(window=low_long_window).min().iloc[-1]
        
        # 如果长期窗口数据不足导致NaN，用短期数据填充
        if pd.isna(high_long): high_long = high_short
        if pd.isna(low_long): low_long = low_short
        
        H = 0.7 * high_short + 0.3 * high_long
        L = 0.7 * low_short + 0.3 * low_long
        
        return {'upper': float(H), 'lower': float(L)}

    def determine_trend(self, df: pd.DataFrame) -> TrendSignal:
        """
        判断趋势状态 (自适应周期策略)
        逻辑：
        1. 优先尝试月线策略 (满12个月/240天): 10月EMA vs 20月EMA
           (用户反馈：12个月数据已足够判断趋势)
        2. 数据不足则降级周线策略 (满3个月/60天): 10周EMA vs 20周EMA
        3. 再次之使用日线策略: 20日均线 vs 60日均线
        """
        days = len(df)
        
        # 1. Monthly Strategy (Preferred)
        # Threshold: 240 days (approx 12 months)
        if days >= 240: 
            try:
                # 'ME' for month end, 'M' fallback
                try:
                    monthly_df = df['close'].resample('ME').last()
                except:
                    monthly_df = df['close'].resample('M').last()
                
                # 只要有10个月以上的数据，就可以尝试计算
                if len(monthly_df) >= 10:
                    # Adjust=False is standard for technical indicators
                    ema10 = monthly_df.ewm(span=10, adjust=False).mean()
                    ema12 = monthly_df.ewm(span=12, adjust=False).mean()
                    
                    if ema10.iloc[-1] >= ema12.iloc[-1]:
                        return TrendSignal.BULL
                    else:
                        return TrendSignal.BEAR
            except Exception:
                # Fallback if resampling fails
                pass

        # 2. Weekly Strategy (Fallback for > 3 months)
        if days >= 60:
            try:
                # 'W' for weekly
                weekly_df = df['close'].resample('W').last()
                
                if len(weekly_df) >= 10:
                    ema10 = weekly_df.ewm(span=10, adjust=False).mean()
                    ema12 = weekly_df.ewm(span=12, adjust=False).mean()
                    
                    if ema10.iloc[-1] >= ema12.iloc[-1]:
                        return TrendSignal.BULL
                    else:
                        return TrendSignal.BEAR
            except:
                pass
        
        # 3. Daily Strategy (Last Resort)
        if days >= 20:
            ma20 = df['close'].rolling(window=20).mean().iloc[-1]
            ma60 = df['close'].rolling(window=60).mean().iloc[-1]
            
            # Handle case where MA60 is NaN (e.g. only 40 days data)
            # If MA60 is NaN, compare price to MA20
            if pd.isna(ma60):
                 if pd.notna(ma20) and df['close'].iloc[-1] >= ma20:
                     return TrendSignal.BULL
                 elif pd.notna(ma20):
                     return TrendSignal.BEAR
            elif ma20 >= ma60:
                return TrendSignal.BULL
            else:
                return TrendSignal.BEAR
                
        return TrendSignal.HOLD

    def calculate_pe_percentile(self, current_pe: float, history_pe: List[float]) -> Optional[float]:
        """计算 PE 历史百分位"""
        if not history_pe or current_pe is None:
            return None # 无数据不给默认值，交由上层处理
            
        history = np.array([x for x in history_pe if x is not None])
        if len(history) == 0:
            return None
            
        return float((history < current_pe).mean() * 100)

    def calculate_correlation(self, series_a: pd.Series, series_b: pd.Series) -> float:
        """计算相关性"""
        if len(series_a) != len(series_b):
            # Align dates
            common_index = series_a.index.intersection(series_b.index)
            if len(common_index) < 10:
                return 0.0
            return float(series_a.loc[common_index].corr(series_b.loc[common_index]))
        return float(series_a.corr(series_b))

    def analyze_volatility_type(self, volatility: float) -> str:
        """分析波动率类型"""
        if volatility < 0.15:
            return "低波动 (Low)"
        elif volatility < 0.25:
            return "中波动 (Medium)"
        elif volatility < 0.35:
            return "高波动 (High)"
        else:
            return "极高波动 (Extreme)"

    def calculate_initial_position(self, 
                                 current_price: float, 
                                 grid_upper: float, 
                                 grid_lower: float, 
                                 valuation_percentile: Optional[float] = None,
                                 is_cyclical: bool = False,
                                 pb_percentile: Optional[float] = None) -> float:
        """
        计算首笔底仓比例 (Initial Position) - 混合双打版
        
        Logic:
        1. Price Score: 基于当前价格在 (Lower, Upper) 区间的位置
           
        2. Valuation Score: 
           - 普通行业: 使用 PE 百分位 (valuation_percentile)
           - 周期性行业: 使用 PB 百分位 (pb_percentile)
        
        3. Cyclical Logic (周期性行业特殊处理):
           - 周期性行业 (银行、地产、有色等) 必须看 PB。
           - 如果有 PB 数据，则使用 PB 估值打分。
           - 如果没有 PB 数据，则降级为只看 Price Rank (忽略 PE)。
           
        4. Final = Average(Price Score, Valuation Score)
        """
        # 1. Calculate Price Score
        if grid_upper <= grid_lower:
            price_rank = 0.5 # Default to mid if invalid range
        else:
            price_rank = (current_price - grid_lower) / (grid_upper - grid_lower)
            
        # Map Rank to Position (Inverse relationship: Lower rank = Higher position)
        if price_rank < 0.20:
            price_pos = 0.50
        elif price_rank < 0.40:
            price_pos = 0.40
        elif price_rank < 0.60:
            price_pos = 0.30
        elif price_rank < 0.80:
            price_pos = 0.20
        else:
            price_pos = 0.10
            
        # 2. Determine which Valuation Metric to use
        target_percentile = valuation_percentile
        
        if is_cyclical:
            # 周期性行业：优先使用 PB
            if pb_percentile is not None:
                target_percentile = pb_percentile
            else:
                # 如果没有 PB 数据，强制忽略 PE (视为 None)
                target_percentile = None
        
        # 3. Calculate Valuation Score
        val_pos = None
        if target_percentile is not None and not np.isnan(target_percentile):
            # Normalize input (handle 0-100 scale)
            vp = target_percentile if target_percentile <= 1.0 else target_percentile / 100.0
            
            if vp < 0.20:
                val_pos = 0.50
            elif vp < 0.40:
                val_pos = 0.40
            elif vp < 0.60:
                val_pos = 0.30
            elif vp < 0.80:
                val_pos = 0.20
            else:
                val_pos = 0.10
        
        # 4. Final Weighted Decision
        if val_pos is not None:
            # Dual Factor: 50% Price + 50% Valuation
            final_pos = (price_pos + val_pos) / 2
            # Round to nearest 10% step (0.1, 0.2, 0.3, 0.4, 0.5)
            # Use standard rounding (add 0.5 then truncate) to ensure 0.45 -> 0.5
            final_pos = int(final_pos * 10 + 0.5) / 10.0
        else:
            # Single Factor: Price only
            final_pos = price_pos
            
        return float(final_pos)

    def analyze_grid_params(self, df: pd.DataFrame, current_pe_percentile: float = None, is_cyclical: bool = False, current_pb_percentile: float = None) -> GridParams:
        """
        综合分析，计算网格参数
        """
        if df.empty:
            return None
            
        # 1. 基础数据
        current_price = df['close'].iloc[-1]
        
        # 2. 计算网格区间 (Price Range)
        grid_range = self.calculate_grid_range(df)
        upper = grid_range['upper']
        lower = grid_range['lower']
        
        # 3. 计算波动率和 ATR (用于网格间距，后续话题)
        vol = self.calculate_volatility(df)

        # 计算网格间距 (Grid Spacing)
        # 逻辑：参考旧系统，间距 = 年化波动率 / 8
        # 优化：对齐到 0.5% 的倍数 (e.g. 1.0%, 1.5%, 2.0%)，避免过于碎的小数
        # 限制：最小 1.0%，最大 5.0%
        if vol > 0:
            raw_spacing = vol / 8.0
            # Round to nearest 0.005 (0.5%)
            # x * 200 -> round -> / 200
            grid_spacing = round(raw_spacing * 200) / 200.0
            grid_spacing = max(0.01, min(0.05, grid_spacing))
        else:
            grid_spacing = 0.02 # 默认 2%

        # 计算 Risk Factor (风险系数)
        # Risk Factor = Current Price / Grid Lower
        # 1.0 = 在底部 (低风险), 1.5 = 高出底部 50% (中高风险)
        if lower > 0:
            risk_factor = current_price / lower
        else:
            risk_factor = 1.0

        # 计算预设极限跌幅 (Max Drawdown for Grid Sizing)
        # 逻辑：当前价格下跌到网格下限的幅度
        if current_price > 0:
            calc_drawdown = (current_price - lower) / current_price
            # 用户要求：移除 15%-50% 的硬性限制，是多少就是多少
            # 但保留非负检查
            max_drawdown = max(0.0, calc_drawdown)
        else:
            max_drawdown = 0.30
        
        # 4. 计算底仓 (Rule No.2)
        initial_pos = self.calculate_initial_position(
            current_price=current_price,
            grid_upper=upper,
            grid_lower=lower,
            valuation_percentile=current_pe_percentile,
            is_cyclical=is_cyclical,
            pb_percentile=current_pb_percentile
        )
        
        # 构建状态描述
        price_rank = (current_price - lower) / (upper - lower) if upper > lower else 0.5
        
        if is_cyclical and current_pb_percentile is not None:
             vp_str = f"{current_pb_percentile:.1f}% (PB)"
        elif current_pe_percentile is not None:
             vp_str = f"{current_pe_percentile:.1f}% (PE)"
        else:
             vp_str = "N/A"
        
        status_msg = f"Price Rank: {price_rank:.1%} | Val Rank: {vp_str}"

        # 暂存结果
        return GridParams(
            grid_spacing=grid_spacing,
            max_drawdown=float(max_drawdown),
            risk_factor=float(risk_factor),
            recommended_position=initial_pos,
            status=status_msg,
            grid_lower_limit=float(lower),
            grid_upper_limit=float(upper)
        )