import os
import sys

# Ensure we can import from current directory
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.append(current_dir)

from core.database import init_db
from core.fetcher import DataFetcher
from core.baidu_fetcher import BaiduFetcher
from import_lixinger import fetch_and_update_lixinger

def run_fetch():
    # current_dir is the root of the project where run_fetch.py resides
    db_path = os.path.join(current_dir, "data", "market.db")
    # Windows path compatibility check
    db_url = f"sqlite:///{db_path}"
    
    csv_path = os.path.join(current_dir, "config", "etf_list.csv")
    
    # Ensure data directory exists
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    
    print(f"Database Path: {db_path}")
    print("Starting Data Fetch...")
    
    # --- Step 1: Lixinger Data (Valuation) ---
    print("\n" + "="*30)
    print("STEP 1: Fetching Lixinger Valuation Data")
    print("="*30)
    try:
        fetch_and_update_lixinger()
    except Exception as e:
        print(f"❌ Lixinger update failed: {e}")

    # --- Step 2: Tushare Data (Market Quotes) ---
    print("\n" + "="*30)
    print("STEP 2: Fetching Market Quotes (Tushare)")
    print("="*30)

    SessionLocal = init_db(db_url)
    session = SessionLocal()
    
    try:
        fetcher = DataFetcher(session)
        
        # 1. Ensure Meta Data is up-to-date
        print("Updating Metadata...")
        fetcher.init_meta_data(csv_path)
        
        # 2. Fetch Quotes
        print("Fetching Market Quotes...")
        fetcher.fetch_daily_data()
        
        # --- Step 3: Baidu Valuation (Nasdaq) ---
        print("\n" + "="*30)
        print("STEP 3: Fetching Supplementary Valuation (Baidu)")
        print("="*30)
        baidu_fetcher = BaiduFetcher(session)
        baidu_fetcher.update_nasdaq_valuation()
        
        print("Data Fetch Complete!")
    except Exception as e:
        print(f"Error during fetch: {e}")
    finally:
        session.close()

if __name__ == "__main__":
    run_fetch()