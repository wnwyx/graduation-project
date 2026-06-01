# price_monitor/spiders/daily_spider.py
import os
import re
import time
import json
import threading
from datetime import datetime
from twisted.internet import threads
import scrapy
from scrapy.utils.project import get_project_settings
from DrissionPage import ChromiumPage, ChromiumOptions

# ========== 直接从 jd_daily.py 复制 ==========
def get_jd_price_by_listen(url, proxy=None):
    co = ChromiumOptions()
    if proxy:
        co.set_proxy(proxy)
    co.set_argument('--disable-blink-features=AutomationControlled')
    co.set_argument('--window-size=1920,1080')
    co.set_argument('--lang=zh-CN')
    page = ChromiumPage(addr_or_opts=co)
    try:
        time.sleep(5)
        page.listen.start('pc_detailpage_wareBusiness')
        page.get(url)
        time.sleep(10)
        requests = page.listen.steps(timeout=20)
        for req in requests:
            if req.response and req.response.body:
                try:
                    data = req.response.body
                    if isinstance(data, str):
                        data = json.loads(data)
                    if data and 'price' in data:
                        price_info = data.get('price', {})
                        final_price = price_info.get('finalPrice', {}).get('price')
                        original_price = price_info.get('p') or price_info.get('op')
                        if final_price or original_price:
                            return {
                                'final_price': float(final_price) if final_price else None,
                                'original_price': float(original_price) if original_price else None
                            }
                except:
                    continue
        return None
    finally:
        page.quit()

# ========== 直接从 tb_daily.py 复制 ==========
def get_taobao_price_from_html(url, page):
    try:
        resp = page.get(url)
        if resp is None:
            return None
        if "验证" in page.title or "登录" in page.title:
            return None
        f1_price = page.ele(".text--jyiUrkMu", index=3)
        l1_price = page.ele(".text--jyiUrkMu")
        f2_price = page.ele(".text--LP7Wf49z", index=3)
        l2_price = page.ele(".text--LP7Wf49z")
        final_price = None
        original_price = None
        if f1_price or l1_price:
            if f1_price:
                original_price = f1_price.text
            else:
                original_price = l1_price.text
            final_price = l1_price.text if l1_price else None
        elif f2_price or l2_price:
            if f2_price:
                original_price = f2_price.text
            else:
                original_price = l2_price.text
            final_price = l2_price.text if l2_price else None
        else:
            return None
        return {
            'final_price': float(final_price),
            'original_price': float(original_price)
        }
    except Exception:
        return None

class DailySpider(scrapy.Spider):
    name = 'daily'
    custom_settings = {
        'ITEM_PIPELINES': {
            'price_monitor.pipelines.DailyPipeline': 301,
        }
    }
    @classmethod
    def from_crawler(cls, crawler, *args, **kwargs):
        from twisted.internet import reactor
        reactor.suggestThreadPoolSize(2)
        print(f"线程池大小已设置为: {reactor.getThreadPool().max}")
        spider = super().from_crawler(crawler, *args, **kwargs)
        return spider

    def __init__(self, category='手机', limit=20, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.category = category
        self.limit = int(limit)
        self.taobao_browser = None
        self._tb_lock = threading.Lock()
        self._init_taobao_browser()

    def _init_taobao_browser(self):
        self.logger.warning("请在弹出的浏览器中登录淘宝（仅首次需要）")
        co = ChromiumOptions().set_local_port(9223)
        co.set_argument('--disable-blink-features=AutomationControlled')
        co.set_argument('--window-size=1920,1080')
        co.set_argument('--lang=zh-CN')
        stealth_js = """
        Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
        Object.defineProperty(navigator, 'languages', {get: () => ['zh-CN', 'zh', 'en']});
        Object.defineProperty(navigator, 'plugins', {get: () => [1,2,3,4,5]});
        window.chrome = { runtime: {} };
        """
        browser = ChromiumPage(addr_or_opts=co)
        browser.run_cdp('Page.addScriptToEvaluateOnNewDocument', source=stealth_js)
        browser.get("https://www.taobao.com")
        input("登录完成后按回车键...")
        self.taobao_browser = browser
        print("淘宝浏览器已就绪，将复用此实例")

    def start_requests(self):
        project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        initial_dir = os.path.join(project_root, 'data', 'initial')
        print(f"初始目录: {initial_dir}")

        # 京东
        jd_file = os.path.join(initial_dir, f"{self.category}_jd_initial.csv")
        if os.path.exists(jd_file):
            import pandas as pd
            df = pd.read_csv(jd_file, encoding='utf-8-sig')
            urls = df['url'].dropna().unique()
            urls = [u for u in urls if 'click.simba' not in u and len(u) < 500]
            urls = urls[:self.limit]
            print(f"京东待抓取商品数: {len(urls)}")
            for url in urls:
                match = re.search(r'/item\.jd\.com/(\d+)\.html', url)
                item_id = match.group(1) if match else ''
                yield scrapy.Request(url=url, callback=self.parse_jd, meta={'item_id': item_id}, dont_filter=True)
        else:
            print(f"京东文件不存在: {jd_file}")

        # 淘宝
        tb_file = os.path.join(initial_dir, f"{self.category}_tb_initial.csv")
        if os.path.exists(tb_file):
            import pandas as pd
            df = pd.read_csv(tb_file, encoding='utf-8-sig')
            urls = df['url'].dropna().unique()
            urls = [u for u in urls if 'click.simba' not in u and len(u) < 500]
            urls = urls[:self.limit]
            print(f"淘宝待抓取商品数: {len(urls)}")
            for url in urls:
                match = re.search(r'id=(\d+)', url)
                if not match:
                    match = re.search(r'/(\d+)\.htm', url)
                item_id = match.group(1) if match else ''
                yield scrapy.Request(url=url, callback=self.parse_taobao, meta={'item_id': item_id}, dont_filter=True)
        else:
            print(f"淘宝文件不存在: {tb_file}")

    def parse_jd(self, response):
        url = response.url
        item_id = response.meta['item_id']
        d = threads.deferToThread(self._fetch_jd_price, url)
        d.addCallback(self._save_price, '京东', url, item_id)
        return d

    def parse_taobao(self, response):
        url = response.url
        item_id = response.meta['item_id']
        d = threads.deferToThread(self._fetch_taobao_price, url)
        d.addCallback(self._save_price, '淘宝', url, item_id)
        return d

    def _fetch_jd_price(self, url):
        return get_jd_price_by_listen(url)

    def _fetch_taobao_price(self, url):
        with self._tb_lock:
            return get_taobao_price_from_html(url, self.taobao_browser)

    def _save_price(self, result, platform, url, item_id):
        if not result or result.get('final_price') is None:
            print(f"获取价格失败: {url}")
            return []  # 返回空列表，可迭代
        from price_monitor.items import DailyItem
        item = DailyItem()
        item['url'] = url
        item['platform'] = platform
        item['item_id'] = item_id
        item['category'] = self.category
        item['price'] = result['final_price']
        item['original_price'] = result.get('original_price')
        item['crawl_time'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        print(f"url: {url},  item_id/sku:{item_id},  原价:{result['original_price']},  现价:{result['final_price']}")
        return [item]  # 返回包含 Item 的列表