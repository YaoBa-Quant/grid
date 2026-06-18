from sqlalchemy import create_engine, Column, String, Integer, Float, Date, Enum, JSON
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import enum

Base = declarative_base()

class TrendSignal(enum.Enum):
    BULL = "BULL"
    HOLD = "HOLD"
    BEAR = "BEAR"

class ETFMeta(Base):
    __tablename__ = 'etf_meta'

    ts_code = Column(String(10), primary_key=True)  # e.g., 510300.SH
    name = Column(String(50))
    
    # Classification
    category = Column(String(20))      # Broad/Sector/Cross-border/Strategy
    sub_category = Column(String(20))  # Tech/Medicine/Consumption...
    asset_class = Column(String(20))   # Core/Satellite/Cyclical/Tactical
    max_weight = Column(Float)         # Max Position Weight
    lxr_code = Column(String(20))      # Lixinger Index Code
    risk_level = Column(Integer)       # 1-5 Scale
    is_cyclical = Column(Integer, default=0) # 0=False, 1=True (Use PB instead of PE)
    
    # Grid Trading Parameters (Default/Reference)
    base_grid_spacing = Column(Float)  # Reference grid spacing (based on long-term volatility)
    max_drawdown_limit = Column(Float) # Estimated max drawdown for safety padding

class ETFPortfolio(Base):
    __tablename__ = 'etf_portfolio'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    ts_code = Column(String(10), index=True) # ETF Code
    ann_date = Column(String(8))             # Announcement Date
    end_date = Column(String(8))             # Report Period End Date
    symbol = Column(String(10))              # Stock Code
    name = Column(String(20))                # Stock Name (Fetched separately)
    mkv = Column(Float)                      # Market Value
    ratio = Column(Float)                    # Weight (stk_mkv_ratio)

class MarketQuote(Base):
    __tablename__ = 'market_quotes'

    id = Column(Integer, primary_key=True, autoincrement=True)
    ts_code = Column(String(10), index=True)
    trade_date = Column(Date, index=True)
    
    # Price Data
    close = Column(Float)
    pct_chg = Column(Float)
    
    # Technical Indicators
    trend_signal = Column(Enum(TrendSignal))
    atr_20 = Column(Float)     # 20-day ATR for grid sizing
    volatility_200 = Column(Float) # 200-day annualized volatility
    
    # Valuation Indicators
    pe_ttm = Column(Float)
    pb = Column(Float)
    pe_percentile = Column(Float) # From Lixinger or Calculated
    pb_percentile = Column(Float) # From Lixinger or Calculated
    market_cap = Column(Float)
    
    # Internal Data (JSON for flexibility)
    _internal_indicators = Column(JSON)

import os

def init_db(db_path=None):
    if db_path is None:
        # Calculate absolute path relative to this file
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        db_file = os.path.join(base_dir, 'data', 'market.db')
        db_path = f'sqlite:///{db_file}'
        
    engine = create_engine(db_path)
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)
