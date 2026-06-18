# 大鸡腿网格交易看板 V2.0

一个基于 `Python + Streamlit + SQLite` 的 ETF 网格交易分析看板
，用于本地查看 ETF 行情、趋势状态、估值分位和资金分配建议。

本项目开源的是**分析代码与本地看板**，不包含任何第三方原始数据、账号凭证、登录态或投资建议。

## 功能简介

- ETF 行情看板
- 趋势状态识别
- 估值分位展示
- 单标的策略分析
- 投资组合分配计算
- 本地 SQLite 数据存储
- 支持通过理杏仁导出 CSV 补充估值数据
- 支持通过 Tushare 获取 ETF 行情数据
- <img width="2190" height="1217" alt="ScreenShot_2026-06-18_105841_958" src="https://github.com/user-attachments/assets/1f949425-5904-403d-867e-e0e628a0542d" />
- <img width="2251" height="1137" alt="ScreenShot_2026-06-18_110138_464" src="https://github.com/user-attachments/assets/65debf0f-ead3-4e31-b8de-33909a5b096a" />

## 技术栈

- Python 3.10+
- Streamlit
- SQLAlchemy
- SQLite
- Pandas / NumPy
- Plotly
- Tushare
- AkShare
- Playwright

## 欢迎加群讨论
<img width="300" height="300" alt="wechat_qr" src="https://github.com/user-attachments/assets/239ea4da-bbb4-458a-a708-8e11db2dbcad" />


## 目录结构

```text
etf_scanner/
├── app.py
├── run_fetch.py
├── import_lixinger.py
├── lixinger_bot.py
├── requirements.txt
├── core/
├── pages/
├── config/
│   └── etf_list.csv
├── data/
└── .streamlit/
```

## 运行环境

建议环境：

- Windows 10/11
- Python 3.10 或更高
- 可正常访问 Tushare / 理杏仁相关页面
- 本地已安装 Chromium 浏览器运行环境（Playwright 会自动安装）

## 安装步骤

### 1. 克隆项目

```powershell
git clone https://github.com/你的用户名/etf_scanner.git
cd etf_scanner
```

### 2. 创建虚拟环境

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### 3. 安装依赖

```powershell
pip install -r requirements.txt
pip install playwright
playwright install chromium
```

### 4. 配置环境变量

请先复制 `.env.example`，并按需填写你自己的配置。

如果你使用 PowerShell 临时设置环境变量，可以执行：

```powershell
$env:TUSHARE_TOKEN="你的 Tushare Token"
$env:LIXINGER_TOKEN=""
$env:LIXINGER_COOKIE=""
```

说明：

- `TUSHARE_TOKEN`：用于抓取 ETF 行情数据
- `LIXINGER_TOKEN` / `LIXINGER_COOKIE`：仅在你自行扩展 API 模式时使用
- 当前项目的理杏仁估值导入主流程，默认是通过浏览器登录后导出 CSV

## 首次使用步骤

### 1. 配置 ETF 列表

编辑文件：

- `config\etf_list.csv`

你可以在这里增删 ETF 标的、分类、估值映射代码等。

### 2. 首次进行理杏仁登录授权

```powershell
python .\lixinger_bot.py auth
```

执行后会打开浏览器，你需要：

1. 手动登录理杏仁
2. 打开你平时查看估值的页面
3. 确认页面表格可见
4. 回到终端按回车保存登录状态

保存的本地状态文件只供你自己本机使用，**不要上传到 GitHub**。

### 3. 首次抓取数据

```powershell
python .\run_fetch.py
```

为了避免首次空库时部分估值分位没有正确写入，建议首次初始化后再执行一次：

```powershell
python .\run_fetch.py
```

如果你发现行情已更新但估值分位仍为空，也可以单独执行：

```powershell
python .\import_lixinger.py
```

### 4. 启动看板

```powershell
streamlit run .\app.py
```

启动后，浏览器会打开本地页面。

## 日常更新

日常更新通常只需要执行：

```powershell
python .\run_fetch.py
```

然后重新启动或刷新 Streamlit 页面：

```powershell
streamlit run .\app.py
```

部分页面内部也提供了“更新数据”按钮，但首次初始化时仍建议先用命令行完成数据准备。

## 数据来源

本项目会使用以下第三方数据来源：

- Tushare：ETF 行情与基础数据
- 理杏仁：指数估值导出数据
- 百度股市通：部分补充估值信息

说明：

- 第三方数据版权和使用规则归原平台所有
- 本仓库默认**不分发第三方原始数据**
- 请使用者自行申请并遵守各平台的接口、页面和数据使用协议

## 哪些文件不能上传

以下文件或内容不应上传到公开仓库：

- `config\lixinger_state.json`
- `config\update_state.json`
- `config\lixinger_url.txt`
- `data\market.db`
- `data\lixingren.csv`
- 任意本地生成的 `.db`、`.csv`、日志文件
- 二维码图片、私人联系方式图片
- 任意明文 Token、Cookie、JWT、账号信息

## 已知注意事项

- 理杏仁自动抓取依赖 Playwright 和本地浏览器环境，不适合零配置云端部署
- 首次空库时，可能需要运行两次 `run_fetch.py`
- 若理杏仁页面结构变化，`lixinger_bot.py` 可能需要调整按钮定位逻辑
- 若 Tushare Token 未正确配置，行情抓取会失败
- 项目更适合本地研究与个人使用，不建议直接作为公网多用户服务部署

## 常见问题

### 1. 为什么启动后页面提示数据库为空？

先执行：

```powershell
python .\run_fetch.py
```

如果仍为空，检查：

- `TUSHARE_TOKEN` 是否有效
- `config\etf_list.csv` 是否存在
- 网络是否正常
- `data\market.db` 是否成功生成

### 2. 为什么理杏仁估值没有导入？

请确认：

- 已先执行 `python .\lixinger_bot.py auth`
- 登录状态未过期
- 目标页面能看到“导出 CSV”按钮
- 已成功生成 `data\lixingren.csv`

必要时重新执行：

```powershell
python .\lixinger_bot.py auth
python .\import_lixinger.py
```

### 3. 为什么别人下载后跑不起来？

最常见原因：

- 没装 `playwright`
- 没执行 `playwright install chromium`
- 没配置 `TUSHARE_TOKEN`
- 直接使用了仓库里不该提交的本地状态文件
- 没先跑数据抓取就直接启动 Streamlit

## 开源说明

欢迎基于本项目进行学习、研究和二次开发。

如果你准备二次分发或商用，请自行确认：

- 第三方数据源协议
- 自己的合规责任
- 投资相关风险披露义务

## 免责声明

本项目仅用于学习研究和策略分析演示，不构成任何投资建议，也不构成收益承诺。

市场有风险，投资需谨慎。请对自己的交易决策负责。



---
如果你是项目维护者，建议在正式发布前，把源码中的明文 Token 改为环境变量读取方式，再对外开放仓库。
