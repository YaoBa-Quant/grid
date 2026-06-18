import os
import sys
import json
import requests
import pandas as pd
from datetime import datetime

# Ensure we can import from current directory
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.append(current_dir)

from core.database import init_db, ETFMeta, MarketQuote
from core.fetcher import DataFetcher

# --- Configuration ---
# 请在此处填入您的理杏仁 Token (API模式) 或 Cookie (网页模式)
# 如果留空，脚本将尝试从环境变量 LIXINGER_TOKEN 读取
LIXINGER_TOKEN = "" 
LIXINGER_COOKIE = "" 

# API URL (Example for Industry PE)
# 注意：理杏仁 API 地址和参数可能随版本变化，请参考官方文档
API_URL = "https://www.lixinger.com/api/anal/i/indices/params"

def fetch_and_update_lixinger():
    print("Initializing Lixinger Data Fetcher...")
    
    # 1. Initialize DB
    db_path = os.path.join(current_dir, "data", "market.db")
    db_url = f"sqlite:///{db_path}"
    SessionLocal = init_db(db_url)
    session = SessionLocal()

    try:
        # 1.5. Update Metadata (Ensure is_cyclical and lxr_code are up-to-date)
        print("Updating ETF Metadata from config...")
        csv_path_meta = os.path.join(current_dir, "config", "etf_list.csv")
        fetcher = DataFetcher(session)
        fetcher.init_meta_data(csv_path_meta)

        # 2. Get List of LXR Codes to fetch
        etfs = session.query(ETFMeta).filter(ETFMeta.lxr_code != 'NONE').all()
        if not etfs:
            print("No ETFs with Lixinger Code found. Please check etf_list.csv.")
            return

        lxr_codes = list(set([e.lxr_code for e in etfs]))
        print(f"Found {len(lxr_codes)} unique Lixinger codes to fetch.")

        # 3. Fetch Data / Auto-Fetch Logic
        print("\n--- Starting Data Fetch Sequence ---")
        
        # Try to run lixinger_bot.py (Playwright Auto-Fetcher)
        bot_script = os.path.join(current_dir, "lixinger_bot.py")
        
        if os.path.exists(bot_script):
            print("🤖 Attempting to run Lixinger Auto-Fetcher (Playwright)...")
            try:
                import subprocess
                # Run the bot in 'fetch' mode
                subprocess.run([sys.executable, bot_script], check=True)
                print("✅ Auto-fetch script execution completed.")
            except Exception as e:
                print(f"⚠️ Auto-fetch failed (You may need to run 'python lixinger_bot.py auth' first): {e}")
        else:
            print(f"Bot script not found at {bot_script}")

        # 4. Import Data (CSV Only)
        # lixinger_bot.py now saves directly to data/lixingren.csv
        csv_path = os.path.join(current_dir, "data", "lixingren.csv")

        if os.path.exists(csv_path):
             print(f"\nFound local CSV at {csv_path}. Importing from file...")
             import_from_csv(session, csv_path)
        else:
             print(f"\n❌ No CSV data found.")
             print("Please run 'python etf_scanner/lixinger_bot.py auth' to set up auto-fetch, or manually download lixingren.csv")

    except Exception as e:
        print(f"Error: {e}")
    finally:
        session.close()

# Removed import_from_json as we switched to CSV download strategy

def import_from_csv(session, csv_path):
    try:
        try:
            df = pd.read_csv(csv_path, encoding='utf-8-sig')
        except:
            df = pd.read_csv(csv_path, encoding='gbk')

        print("Columns:", df.columns.tolist())
        
        code_col = next((c for c in df.columns if '代码' in c), None)
        
        # 优先精确匹配用户指定的列名
        pe_rank_col = 'PE-TTM(分位点%)'
        pb_rank_col = 'PB(分位点%)'

        if pe_rank_col not in df.columns:
            # 如果找不到，尝试模糊匹配
            print(f"Warning: Exact column '{pe_rank_col}' not found. Trying fuzzy match...")
            pe_rank_col = next((c for c in df.columns 
                                if '分位' in c and 'PE' in c 
                                and not any(x in c for x in ['20%', '50%', '80%', '最大', '最小'])), None)
        
        if pb_rank_col not in df.columns:
             # Fuzzy match for PB Rank
             pb_rank_col = next((c for c in df.columns 
                                if '分位' in c and 'PB' in c 
                                and not any(x in c for x in ['20%', '50%', '80%', '最大', '最小'])), None)

        if not code_col or not pe_rank_col:
            print(f"Could not identify Code column or PE-Rank column (Target: {pe_rank_col}).")
            return

        print(f"Using PE Rank Column: {pe_rank_col}")
        print(f"Using PB Rank Column: {pb_rank_col}")
    
    # 获取数据库中所有的 lxr_code 用于调试对比
        db_lxr_codes = set()
        etfs = session.query(ETFMeta).filter(ETFMeta.lxr_code != 'NONE').all()
        for e in etfs:
            db_lxr_codes.add(e.lxr_code)
        print(f"Database contains {len(db_lxr_codes)} unique LXR codes: {list(db_lxr_codes)[:10]} ...")

        count = 0
        match_log = [] # Collect log to avoid spamming terminal too much
        
        for _, row in df.iterrows():
            lxr_code_raw = str(row[code_col]).strip()
            # Clean up Excel format like '="000300"'
            lxr_code = lxr_code_raw.replace('="', '').replace('"', '')
            
            val_raw = str(row[pe_rank_col])
            # Clean up value format like '=0.0103' or '="0.0103"'
            val_clean = val_raw.replace('="', '').replace('=', '').replace('"', '')
            
            pb_val_clean = None
            if pb_rank_col:
                 pb_val_raw = str(row[pb_rank_col])
                 pb_val_clean = pb_val_raw.replace('="', '').replace('=', '').replace('"', '')
            
            # Debug log for first few rows
            if len(match_log) < 5:
                status = "MATCH" if lxr_code in db_lxr_codes else "NO MATCH"
                match_log.append(f"Row Code: {lxr_code_raw} -> {lxr_code} | DB Match: {status} | PE Val: {val_raw} -> {val_clean}")
            
            try:
                f_val = float(val_clean)
            except (ValueError, TypeError):
                 f_val = None

            f_pb_val = None
            if pb_val_clean:
                try:
                    f_pb_val = float(pb_val_clean)
                except: pass

            # Convert decimal to percentile (0-100) if needed
            # Assuming if value <= 1.0, it is in decimal format (e.g. 0.5 -> 50%)
            if f_val is not None and f_val <= 1.0:
                f_val = f_val * 100
            
            if f_pb_val is not None and f_pb_val <= 1.0:
                f_pb_val = f_pb_val * 100

            etfs = session.query(ETFMeta).filter(ETFMeta.lxr_code == lxr_code).all()
            for etf in etfs:
                # Update MarketQuote
                quote = session.query(MarketQuote).filter(
                    MarketQuote.ts_code == etf.ts_code
                ).order_by(MarketQuote.trade_date.desc()).first()
                
                if quote:
                    try:
                        if f_val is not None: quote.pe_percentile = f_val
                        if f_pb_val is not None: quote.pb_percentile = f_pb_val
                        count += 1
                    except: pass
                else:
                     # Log if we found ETF but no quote
                     if len(match_log) < 10:
                         match_log.append(f"  WARNING: Found ETF {etf.ts_code} for {lxr_code} but NO MarketQuote found!")

        print("\n--- Matching Process Sample Log ---")
        for log in match_log:
            print(log)
        print("-----------------------------------")
        
        session.commit()
        print(f"Updated {count} records from CSV.")
        
        if count == 0:
            print("\n--- Debug Info ---")
            print("Why 0 records? Possible reasons:")
            print("1. Database is empty (Need to run rebuild_db.py & run_fetch.py first)")
            print("2. 'lxr_code' in database doesn't match CSV '指数代码'")
            print("3. No MarketQuote records found for the dates in CSV")
            
            print("\nSample LXR Codes in Database:")
            sample_etfs = session.query(ETFMeta).filter(ETFMeta.lxr_code != 'NONE').limit(5).all()
            if not sample_etfs:
                print("  (No ETFs with lxr_code found in DB)")
            for e in sample_etfs:
                print(f"  {e.ts_code}: {e.lxr_code}")
                
            print("\nSample Codes in CSV:")
            if code_col:
                print(df[code_col].head(5).tolist())
            print("------------------")
        
    except Exception as e:
        print(f"CSV Import Error: {e}")

if __name__ == "__main__":
    fetch_and_update_lixinger()