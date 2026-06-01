import os
import json

BOT_NAME = 'price_monitor'

SPIDER_MODULES = ['price_monitor.spiders']
NEWSPIDER_MODULE = 'price_monitor.spiders'

# 读取共享浏览器端口
port_file = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'browser_port.json')
try:
    with open(port_file, 'r') as f:
        data = json.load(f)
        SHARED_BROWSER_ADDR = f'127.0.0.1:{data["port"]}'
except:
    SHARED_BROWSER_ADDR = '127.0.0.1:9222'
    print("警告：未找到 browser_port.json，使用默认端口 9222")


# 允许 302 状态码，便于检测京东反爬
HTTPERROR_ALLOWED_CODES = [302]

# 禁用自动重定向，以便在回调中处理重定向
REDIRECT_ENABLED = False

# 并发控制（同时打开的标签页数）
CONCURRENT_REQUESTS = 3
DOWNLOAD_DELAY = 0          # 对 DrissionPage 无效，但保留
LOG_LEVEL = 'ERROR'

# 不再设置 TWISTED_REACTOR，因为已在 run.py 中手动安装 asyncio