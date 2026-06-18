import tushare as ts
import pandas as pd
import akshare as ak
from datetime import datetime, timedelta
import time
from sqlalchemy.orm import Session
from .database import ETFMeta, MarketQuote, ETFPortfolio, init_db, TrendSignal
import re

# 初始化 Tushare
TOKEN = ''
ts.set_token(TOKEN)
pro = ts.pro_api()

class DataFetcher:
    def __init__(self, db_session: Session):
        self.session = db_session
        self.index_valuation_cache = {} # Cache for index valuation
        
    def init_meta_data(self, csv_path='etf_scanner/config/etf_list.csv'):
        """从CSV初始化ETF基础信息"""
        try:
            df = pd.read_csv(csv_path)
            # Upsert logic to support updates and new fields
            count_added = 0
            count_updated = 0
            
            for _, row in df.iterrows():
                meta = self.session.query(ETFMeta).filter_by(ts_code=row['ts_code']).first()

                lxr_code = row.get('lxr_code')
                if pd.isna(lxr_code) or lxr_code == '':
                    lxr_code = 'NONE'
                
                # Check for is_cyclical column, default to 0 if missing
                is_cyc = 0
                if 'is_cyclical' in row:
                     val = row['is_cyclical']
                     if pd.notna(val) and (str(val).lower() == 'true' or str(val) == '1'):
                         is_cyc = 1

                if meta:
                    # Update existing
                    meta.category = row['category']
                    meta.sub_category = row['sub_category']
                    meta.asset_class = row.get('asset_class')
                    meta.max_weight = row.get('max_weight')
                    meta.lxr_code = lxr_code
                    meta.is_cyclical = is_cyc
                    count_updated += 1
                else:
                    # Insert new
                    meta = ETFMeta(
                        ts_code=row['ts_code'],
                        name=row['name'],
                        category=row['category'],
                        sub_category=row['sub_category'],
                        asset_class=row.get('asset_class'),
                        max_weight=row.get('max_weight'),
                        lxr_code=lxr_code,
                        is_cyclical=is_cyc
                    )
                    self.session.add(meta)
                    count_added += 1
            
            self.session.commit()
            print(f"Metadata init: Added {count_added}, Updated {count_updated} ETFs.")
                
        except Exception as e:
            print(f"Error initializing metadata: {e}")
            self.session.rollback()

    def fetch_daily_data(self, days=365*5):
        """抓取日线行情 (为了计算波动率和趋势，默认抓取3年数据)"""
        etfs = self.session.query(ETFMeta).all()
        start_date = (datetime.now() - timedelta(days=days)).strftime('%Y%m%d')
        end_date = datetime.now().strftime('%Y%m%d')
        
        print(f"Fetching daily data from {start_date} to {end_date}...")
        
        for etf in etfs:
            try:
                # 1. 获取 ETF 自身行情 (日线) - 手动实现前复权
                # Tushare ts.pro_bar(asset='FD', adj='qfq') 对部分 ETF 无效，因此改为手动计算
                
                # A. 获取原始行情
                df = pro.fund_daily(ts_code=etf.ts_code, start_date=start_date, end_date=end_date)
                
                if df is None or df.empty:
                    print(f"No data for {etf.ts_code}")
                    continue

                # B. 获取复权因子
                # 获取该时间段内的因子
                adj_df = pro.fund_adj(ts_code=etf.ts_code, start_date=start_date, end_date=end_date)
                
                # 获取最新因子 (用于计算前复权)
                # 尝试获取最近的一条因子数据作为 current_latest_factor
                # 注意：如果 start_date 到 end_date 涵盖了最新日期，则 adj_df 里最大的日期就是 latest。
                # 但为了保险（比如只更新过去某段），我们需要查询全局最新的因子。
                latest_factor = 1.0
                try:
                    # 获取最新的一条因子
                    latest_adj_rec = pro.fund_adj(ts_code=etf.ts_code, limit=1)
                    if not latest_adj_rec.empty:
                        latest_factor = float(latest_adj_rec.iloc[0]['adj_factor'])
                except Exception as e:
                    print(f"Error fetching latest adj_factor for {etf.ts_code}: {e}")

                # C. 合并并计算前复权价格
                if not adj_df.empty:
                    # 确保日期列格式一致
                    # fund_daily 返回的 trade_date 是 string 'YYYYMMDD'
                    # fund_adj 返回的 trade_date 也是 string 'YYYYMMDD'
                    df = pd.merge(df, adj_df[['trade_date', 'adj_factor']], on='trade_date', how='left')
                    
                    # 填充缺失因子 (使用前一天的因子)
                    # 注意：数据是按日期降序排列的还是升序？Tushare通常返回降序。
                    # 如果是降序，ffill 会用"后一天"的数据填充"前一天"，这在因子逻辑上是反的？
                    # 因子通常是除权日变动。
                    # 最好先按日期升序排序，ffill，然后再恢复。
                    df = df.sort_values('trade_date', ascending=True)
                    df['adj_factor'] = df['adj_factor'].ffill().fillna(1.0)
                    
                    # 计算前复权价格 QFQ = Price * (Factor / Latest_Factor)
                    # 如果 Factor 是 1.0 (未获取到)，则价格不变
                    ratio = df['adj_factor'] / latest_factor
                    df['close'] = df['close'] * ratio
                    df['high'] = df['high'] * ratio
                    df['low'] = df['low'] * ratio
                    df['open'] = df['open'] * ratio
                    
                    # 恢复可能的降序（虽然写入数据库时不care，但保持习惯）
                    df = df.sort_values('trade_date', ascending=False)
                
                # 2. Prepare data for insertion
                df['trade_date_dt'] = pd.to_datetime(df['trade_date'])
                df_merged = df.sort_values('trade_date_dt')
                
                # pe_ttm/pb will be None for now, to be updated by import_lixinger.py
                if 'pe_ttm' not in df_merged.columns:
                    df_merged['pe_ttm'] = None
                if 'pb' not in df_merged.columns:
                    df_merged['pb'] = None

                # 写入数据库
                # 检查最新日期，只增量更新
                last_record = self.session.query(MarketQuote).filter_by(ts_code=etf.ts_code).order_by(MarketQuote.trade_date.desc()).first()
                last_date = last_record.trade_date.strftime('%Y%m%d') if last_record else '19000101'
                
                # 过滤出新数据
                df_merged = df_merged[df_merged['trade_date'] > last_date]
                
                if df_merged.empty:
                    print(f"{etf.name} ({etf.ts_code}) is up to date.")
                    continue
                    
                records_to_add = []
                for _, row in df_merged.iterrows():
                    quote = MarketQuote(
                        ts_code=row['ts_code'],
                        trade_date=row['trade_date_dt'].date(),
                        close=row['close'],
                        pct_chg=row['pct_chg'],
                        pe_ttm=row['pe_ttm'] if pd.notna(row['pe_ttm']) else None,
                        pb=row['pb'] if pd.notna(row['pb']) else None
                    )
                    records_to_add.append(quote)
                
                if records_to_add:
                    self.session.add_all(records_to_add)
                    self.session.commit()
                    print(f"Updated {len(records_to_add)} records for {etf.name}")
                
                # Tushare 频率限制
                time.sleep(0.3)
                
            except Exception as e:
                print(f"Error fetching data for {etf.ts_code}: {e}")
                self.session.rollback()

if __name__ == "__main__":
    # 测试脚本
    SessionLocal = init_db()
    db = SessionLocal()
    fetcher = DataFetcher(db)
    
    print("Starting data fetch process...")
    
    # 1. 初始化元数据
    print("1. Initializing metadata...")
    fetcher.init_meta_data()
    
    # 2. 抓取行情 (首次运行耗时较长)
    # 建议首次运行后，日常只需运行 fetch_daily_data(days=5) 抓取最近几天
    print("2. Fetching daily market data (3 years)...")
    fetcher.fetch_daily_data(days=365*3) 
    
    print("All data fetch tasks completed.")
    db.close()