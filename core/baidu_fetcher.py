import requests
import json
import re
from datetime import datetime
from sqlalchemy.orm import Session
from .database import MarketQuote, ETFMeta

class BaiduFetcher:
    def __init__(self, session: Session):
        self.session = session
        self.headers = {
            "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 13_2_3 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/13.0.3 Mobile/15E148 Safari/604.1",
            "Referer": "https://gushitong.baidu.com/"
        }

    def fetch_valuation(self, baidu_code: str, market: str = "us"):
        """
        Fetch valuation data from Baidu Gushitong.
        
        Args:
            baidu_code (str): The stock/index code in Baidu (e.g., "NDAQ").
            market (str): Market code (default "us").
            
        Returns:
            dict: {"pe": float, "pe_percentile": float} or None if failed.
        """
        # URL provided by user
        url = "https://gushitong.baidu.com/opendata"
        params = {
            "openapi": "1",
            "dspName": "iphone",
            "tn": "tangram",
            "client": "app",
            "query": "市盈率(TTM)",
            "code": baidu_code,
            "word": "",
            "resource_id": "51171",
            "srcid": "51171",
            "market": market,
            "tag": "市盈率(TTM)",
            "skip_industry": "1",
            "chart_select": "近五年",
            "from": "rating",
            "isNew": "1",
            "finClientType": "pc"
        }

        try:
            response = requests.get(url, params=params, headers=self.headers, timeout=10)
            response.raise_for_status()
            data = response.json()
            
            # Navigate JSON structure
            result_list = data.get("Result", [])
            if not result_list:
                print(f"BaiduFetcher: No result for {baidu_code}")
                return None
                
            tpl_data = result_list[0].get("DisplayData", {}).get("resultData", {}).get("tplData", {})
            
            # Recursive search for 'curTagValue'
            target_dict = self._find_key(tpl_data, "curTagValue")
            
            if not target_dict:
                print(f"BaiduFetcher: Could not find 'curTagValue' in response for {baidu_code}")
                return None
            
            cur_pe = float(target_dict.get("curTagValue"))
            p70 = float(target_dict.get("seventyTantile"))
            p30 = float(target_dict.get("thirtyTantile"))
            
            # Linear Interpolation
            # Slope = (70 - 30) / (p70 - p30)
            if p70 == p30:
                percentile = 50.0 # Avoid division by zero
            else:
                slope = (70 - 30) / (p70 - p30)
                diff = cur_pe - p70
                percentile = 70 + diff * slope
                
            # Cap percentile between 0 and 100
            percentile = max(0.0, min(100.0, percentile))
            
            return {
                "pe": cur_pe,
                "pe_percentile": percentile
            }

        except Exception as e:
            print(f"BaiduFetcher Error ({baidu_code}): {e}")
            return None

    def _find_key(self, data, target_key):
        if isinstance(data, dict):
            if target_key in data:
                return data
            for key, value in data.items():
                res = self._find_key(value, target_key)
                if res: return res
        elif isinstance(data, list):
            for item in data:
                res = self._find_key(item, target_key)
                if res: return res
        return None

    def update_nasdaq_valuation(self):
        """
        Special task to update Nasdaq valuation using Baidu data.
        """
        print("Fetching Nasdaq (NDAQ) valuation from Baidu...")
        
        # 1. Fetch Data
        # User specified code=NDAQ
        val_data = self.fetch_valuation("NDAQ")
        
        if not val_data:
            print("Failed to fetch Nasdaq valuation.")
            return

        print(f"Fetched Nasdaq Data: PE={val_data['pe']}, Percentile={val_data['pe_percentile']:.2f}%")
        
        # 2. Update Database
        # Target ETF: 159941.SZ (Nasdaq ETF)
        ts_code = "159941.SZ"
        
        quote = self.session.query(MarketQuote).filter(
            MarketQuote.ts_code == ts_code
        ).order_by(MarketQuote.trade_date.desc()).first()
        
        if not quote:
            print(f"No existing quote found for {ts_code}. Skipping update.")
            return
            
        quote.pe_ttm = val_data['pe']
        quote.pe_percentile = val_data['pe_percentile']
        
        try:
            self.session.commit()
            print(f"Successfully updated {ts_code} valuation.")
        except Exception as e:
            self.session.rollback()
            print(f"Database commit failed: {e}")
import requests
import json
import re
from datetime import datetime
from sqlalchemy.orm import Session
from .database import MarketQuote, ETFMeta

class BaiduFetcher:
    def __init__(self, session: Session):
        self.session = session
        self.headers = {
            "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 13_2_3 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/13.0.3 Mobile/15E148 Safari/604.1",
            "Referer": "https://gushitong.baidu.com/"
        }

    def fetch_valuation(self, baidu_code: str, market: str = "us"):
        """
        Fetch valuation data from Baidu Gushitong.
        
        Args:
            baidu_code (str): The stock/index code in Baidu (e.g., "NDAQ").
            market (str): Market code (default "us").
            
        Returns:
            dict: {"pe": float, "pe_percentile": float} or None if failed.
        """
        # URL provided by user
        url = "https://gushitong.baidu.com/opendata"
        params = {
            "openapi": "1",
            "dspName": "iphone",
            "tn": "tangram",
            "client": "app",
            "query": "市盈率(TTM)",
            "code": baidu_code,
            "word": "",
            "resource_id": "51171",
            "srcid": "51171",
            "market": market,
            "tag": "市盈率(TTM)",
            "skip_industry": "1",
            "chart_select": "近五年",
            "from": "rating",
            "isNew": "1",
            "finClientType": "pc"
        }

        try:
            response = requests.get(url, params=params, headers=self.headers, timeout=10)
            response.raise_for_status()
            data = response.json()
            
            # Navigate JSON structure
            # Result -> [0] -> DisplayData -> resultData -> tplData -> result -> headerInfo -> tradeItem
            # Wait, user described: "curTagValue", "seventyTantile", "thirtyTantile"
            # I need to find where these keys are.
            # Based on common API structures, they might be in 'tplData' or 'result'.
            # Let's inspect the structure dynamically or use the user's hint.
            
            # Since I can't inspect the real response, I have to rely on the user's description and general JSON traversal.
            # Usually these APIs return a nested structure.
            
            result_list = data.get("Result", [])
            if not result_list:
                print(f"BaiduFetcher: No result for {baidu_code}")
                return None
                
            tpl_data = result_list[0].get("DisplayData", {}).get("resultData", {}).get("tplData", {})
            
            # The user mentioned "curTagValue", "seventyTantile", "thirtyTantile".
            # Let's search for these keys in the payload.
            # It's likely under `result` -> `headerInfo` or similar.
            
            # Let's try to find the specific dictionary containing these keys.
            # I'll implement a deep search if I don't know the exact path, but better to look for `curTagValue` specifically.
            
            # Assumption: The data is likely in tplData -> result -> something
            res_data = tpl_data.get("result", {})
            
            # Often Baidu APIs have a 'headerInfo' or 'structureInfo'
            # Let's assume it's directly accessible or deeply nested.
            # I will print the keys if I were debugging, but here I must write the code.
            
            # Let's try to look for the values.
            # User said: "curTagValue" label behind current PE.
            
            # Let's try to extract from 'tplData' directly if it's flat, or look into 'result'.
            # A common pattern for Baidu finance is `tplData` -> `result` -> `lineData` or `header`.
            
            # I will use a recursive search helper to find the dict containing 'curTagValue'
            target_dict = self._find_key(tpl_data, "curTagValue")
            
            if not target_dict:
                print(f"BaiduFetcher: Could not find 'curTagValue' in response for {baidu_code}")
                return None
            
            cur_pe = float(target_dict.get("curTagValue"))
            p70 = float(target_dict.get("seventyTantile"))
            p30 = float(target_dict.get("thirtyTantile"))
            
            # Linear Interpolation
            # Slope = (70 - 30) / (p70 - p30)
            if p70 == p30:
                percentile = 50.0 # Avoid division by zero
            else:
                slope = (70 - 30) / (p70 - p30)
                diff = cur_pe - p70
                percentile = 70 + diff * slope
                
            # Cap percentile between 0 and 100
            percentile = max(0.0, min(100.0, percentile))
            
            return {
                "pe": cur_pe,
                "pe_percentile": percentile
            }

        except Exception as e:
            print(f"BaiduFetcher Error ({baidu_code}): {e}")
            return None

    def _find_key(self, data, target_key):
        if isinstance(data, dict):
            if target_key in data:
                return data
            for key, value in data.items():
                res = self._find_key(value, target_key)
                if res: return res
        elif isinstance(data, list):
            for item in data:
                res = self._find_key(item, target_key)
                if res: return res
        return None

    def update_nasdaq_valuation(self):
        """
        Special task to update Nasdaq valuation using Baidu data.
        """
        print("Fetching Nasdaq (NDAQ) valuation from Baidu...")
        
        # 1. Fetch Data
        # User specified code=NDAQ
        val_data = self.fetch_valuation("NDAQ")
        
        if not val_data:
            print("Failed to fetch Nasdaq valuation.")
            return

        print(f"Fetched Nasdaq Data: PE={val_data['pe']}, Percentile={val_data['pe_percentile']:.2f}%")
        
        # 2. Update Database
        # Target ETF: 159941.SZ (Nasdaq ETF)
        # We need to find the latest record and update it, or insert a new one if today's is missing.
        
        ts_code = "159941.SZ"
        today = datetime.now().date()
        
        quote = self.session.query(MarketQuote).filter(
            MarketQuote.ts_code == ts_code
        ).order_by(MarketQuote.trade_date.desc()).first()
        
        if not quote:
            print(f"No existing quote found for {ts_code}. Skipping update.")
            return
            
        # If the latest quote is today (or recent), update it.
        # If it's old, maybe we shouldn't update valuation on old price?
        # But usually we want the latest valuation.
        
        # Strategy: Update the LATEST available quote's valuation.
        # Even if price is T-1, the valuation is T.
        
        quote.pe_ttm = val_data['pe']
        quote.pe_percentile = val_data['pe_percentile']
        
        # Also check for S&P 500? User only asked for Nasdaq.
        
        try:
            self.session.commit()
            print(f"Successfully updated {ts_code} valuation.")
        except Exception as e:
            self.session.rollback()
            print(f"Database commit failed: {e}")