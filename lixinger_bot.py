import sys
import os
import json
import time
from playwright.sync_api import sync_playwright

# Configuration
# 状态文件保存位置
STATE_FILE = os.path.join(os.path.dirname(__file__), 'config', 'lixinger_state.json')
# 抓取到的数据保存位置 (现在是 CSV)
DATA_FILE = os.path.join(os.path.dirname(__file__), 'data', 'lixingren.csv')
# URL 配置文件
URL_FILE = os.path.join(os.path.dirname(__file__), 'config', 'lixinger_url.txt')

# 默认目标 URL (用户可以在 auth 阶段覆盖)
DEFAULT_URL = "https://www.lixinger.com/analytics/index/dashboard/value"

def auth():
    """
    交互式认证模式：
    启动浏览器，让用户手动登录，并导航到目标数据页面。
    登录完成并确认后，保存 Session 状态和当前 URL。
    """
    with sync_playwright() as p:
        print("🔵 正在启动浏览器...")
        browser = p.chromium.launch(headless=False)
        context = browser.new_context()
        page = context.new_page()
        
        print("正在打开理杏仁首页...")
        page.goto("https://www.lixinger.com/")
        
        print("\n" + "="*40)
        print("👉 操作指南:")
        print("1. 在弹出的浏览器中，登录您的理杏仁账号。")
        print("2. 登录后，点击进入您平时查看估值的页面（如：指数估值 > 仪表盘）。")
        print("3. 确保页面上显示了您想要抓取的数据表格。")
        print("4. 完成上述步骤后，回到这里按 [回车] 键保存状态。")
        print("="*40 + "\n")
        
        input("✅ 完成操作后，请按回车键继续...")
        
        # 1. 保存 Session (Cookies, LocalStorage)
        os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
        context.storage_state(path=STATE_FILE)
        print(f"✅ 登录状态已保存至: {STATE_FILE}")
        
        # 2. 保存当前 URL (方便下次直接访问)
        current_url = page.url
        print(f"✅ 目标 URL 已记录: {current_url}")
        with open(URL_FILE, 'w', encoding='utf-8') as f:
            f.write(current_url)
            
        browser.close()
        print("🎉 设置完成！现在可以运行抓取模式了。")

def fetch():
    """
    自动抓取模式：
    加载保存的 Session，后台访问目标 URL。
    模拟点击 '导出CSV' 按钮，并保存下载文件。
    """
    if not os.path.exists(STATE_FILE):
        print(f"❌ 未找到登录状态文件: {STATE_FILE}")
        print("请先运行: python lixinger_bot.py auth")
        return

    target_url = DEFAULT_URL
    if os.path.exists(URL_FILE):
        with open(URL_FILE, 'r', encoding='utf-8') as f:
            target_url = f.read().strip()

    print(f"🚀 正在启动后台抓取，目标: {target_url}")
    print("👀 为了方便排查问题，将使用【有头模式】运行，请观察弹出的浏览器窗口...")
    
    with sync_playwright() as p:
        # Change to headless=False to let user see what happens
        browser = p.chromium.launch(headless=True)
        # 加载状态
        context = browser.new_context(storage_state=STATE_FILE)
        page = context.new_page()
        
        try:
            print("⏳ 正在加载页面...")
            page.goto(target_url, wait_until="domcontentloaded") # wait_until="networkidle" can be too strict
            page.wait_for_timeout(5000) # 等待页面渲染
            
            # Check if redirected to login
            if "login" in page.url or "登录" in page.title():
                print("⚠️ 检测到可能跳转到了登录页面。请重新运行 'python lixinger_bot.py auth' 更新登录状态。")
                browser.close()
                return

            # 定位下载按钮
            print("🔍 正在寻找 '导出CSV' 按钮...")
            
            # Check if button exists first
            csv_btn = page.get_by_text("导出CSV", exact=False)
            if csv_btn.count() == 0:
                 # Try icon selector
                 csv_btn = page.locator("button:has(.fa-download)")
            
            if csv_btn.count() > 0:
                print("✅ 找到导出按钮，准备点击...")
                # Start waiting for download before clicking
                with page.expect_download(timeout=30000) as download_info:
                    # Force click if needed or just click
                    csv_btn.first.click()
                
                download = download_info.value
                print(f"⬇️ 开始下载: {download.suggested_filename}")
                
                # Save to specific path
                os.makedirs(os.path.dirname(DATA_FILE), exist_ok=True)
                download.save_as(DATA_FILE)
                print(f"✅ 文件已保存至: {DATA_FILE}")
            else:
                print("❌ 未找到 '导出CSV' 按钮。请确认页面是否包含该按钮，或手动运行 auth 模式确认页面内容。")
                print(f"当前页面标题: {page.title()}")
                
        except Exception as e:
            print(f"❌ 下载失败: {e}")

        browser.close()

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == 'auth':
        auth()
    else:
        fetch()