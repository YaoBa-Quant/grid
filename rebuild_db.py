import os
import sys

# Ensure we can import from etf_scanner.core
current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(current_dir, 'etf_scanner'))

from core.database import init_db
from core.fetcher import DataFetcher

def rebuild_database():
    db_path = os.path.join(current_dir, "etf_scanner", "data", "market.db")
    
    # 1. Delete existing DB
    if os.path.exists(db_path):
        try:
            os.remove(db_path)
            print(f"Deleted old database: {db_path}")
        except Exception as e:
            print(f"Error deleting database: {e}")
            print("Please close any applications using the database and try again.")
            return

    # 2. Re-initialize
    db_url = f"sqlite:///{db_path}"
    print(f"Initializing new database at {db_url}")
    
    # Create tables
    SessionLocal = init_db(db_url)
    session = SessionLocal()
    
    # 3. Import Meta Data
    csv_path = os.path.join(current_dir, "etf_scanner", "config", "etf_list.csv")
    if not os.path.exists(csv_path):
        print(f"Error: Config file not found at {csv_path}")
        return
        
    print("Importing ETF metadata...")
    try:
        fetcher = DataFetcher(session)
        fetcher.init_meta_data(csv_path)
        print("Database rebuild complete!")
    except Exception as e:
        print(f"Error during import: {e}")
    finally:
        session.close()

if __name__ == "__main__":
    rebuild_database()