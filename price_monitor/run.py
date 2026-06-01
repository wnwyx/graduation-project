# run.py
import sys
import asyncio
from twisted.internet import asyncioreactor

# Windows 上强制使用 SelectorEventLoop（与 asyncio 反应器兼容）
if sys.platform == 'win32':
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

# 安装 asyncio 反应器（必须在任何 Scrapy 组件导入前执行）
asyncioreactor.install()

from scrapy.cmdline import execute

if __name__ == '__main__':
    argv = ['scrapy', 'crawl', sys.argv[1]] + sys.argv[2:]
    execute(argv=argv)