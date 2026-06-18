import os
import json
import time
from datetime import datetime, timedelta

STATE_FILE = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'config', 'update_state.json')

class UpdateManager:
    def __init__(self, cooldown_minutes=240): # Default 4 hours cooldown
        self.cooldown_minutes = cooldown_minutes
        self.state = self._load_state()

    def _load_state(self):
        if not os.path.exists(STATE_FILE):
            return {"is_updating": False, "last_update": "2000-01-01 00:00:00", "start_time": 0}
        try:
            with open(STATE_FILE, 'r') as f:
                return json.load(f)
        except:
            return {"is_updating": False, "last_update": "2000-01-01 00:00:00", "start_time": 0}

    def _save_state(self):
        os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
        with open(STATE_FILE, 'w') as f:
            json.dump(self.state, f)

    def can_update(self):
        """
        Check if we can run an update.
        Returns: (bool, reason_message)
        """
        # 1. Check if already running
        if self.state["is_updating"]:
            # Timeout check: If running for > 15 mins, assume crashed and reset
            if time.time() - self.state.get("start_time", 0) > 900: 
                self.reset_lock()
                return True, "Previous lock timed out"
            return False, "系统正在更新中，请稍候..."

        # 2. Check cooldown
        last_str = self.state.get("last_update", "2000-01-01 00:00:00")
        last_dt = datetime.strptime(last_str, "%Y-%m-%d %H:%M:%S")
        if datetime.now() - last_dt < timedelta(minutes=self.cooldown_minutes):
            return False, f"数据已是最新 (上次更新: {last_str})，无需频繁更新。"

        return True, "OK"

    def start_update(self):
        self.state["is_updating"] = True
        self.state["start_time"] = time.time()
        self._save_state()

    def finish_update(self, success=True):
        self.state["is_updating"] = False
        if success:
            self.state["last_update"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self._save_state()
        
    def reset_lock(self):
        self.state["is_updating"] = False
        self._save_state()

    def get_last_update_time(self):
        return self.state.get("last_update", "N/A")