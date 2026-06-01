# price_monitor/spiders/initial_spider.py
import os
import time
import re
import random
from urllib.parse import quote
from datetime import date
from twisted.internet import threads
import scrapy
from DrissionPage.common import Keys
from price_monitor.utils.browser import SharedBrowser
from scrapy.utils.project import get_project_settings
def extract_numbers(text):
    match = re.search(r'[\d.]+', str(text))
    return float(match.group()) if match else 0
class InitialSpider(scrapy.Spider):
    name = 'initial'
    custom_settings = {
        'ITEM_PIPELINES': {
            'price_monitor.pipelines.InitialPipeline': 300,
        }
    }
    @classmethod
    def from_crawler(cls, crawler, *args, **kwargs):
        from twisted.internet import reactor
        reactor.suggestThreadPoolSize(2)
        print(f"线程池大小已设置为: {reactor.getThreadPool().max}")
        spider = super().from_crawler(crawler, *args, **kwargs)
        return spider
    def __init__(self, keywords=None, start_page=1, end_page=10, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not keywords:
            raise ValueError("请提供关键词，例如：-a keywords=手机")
        self.keywords = [k.strip() for k in keywords.split(',')]
        self.user_start = int(start_page)
        self.end_page = int(end_page)
        settings = get_project_settings()
        self.browser = SharedBrowser(settings.get('SHARED_BROWSER_ADDR', '127.0.0.1:9222'))
        self.page = self.browser.get_page()
        # 进度存储目录
        self.progress_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'progress')
        os.makedirs(self.progress_dir, exist_ok=True)
        # 实际起始页（断点优先）
        self.actual_start_jd = {}
        self.actual_start_tb = {}
        for kw in self.keywords:
            prog_jd = self._load_progress(kw, '京东')
            if prog_jd is not None:
                self.actual_start_jd[kw] = prog_jd + 1
                print(f"京东 {kw}: 断点 {prog_jd}，从第 {prog_jd + 1} 页开始")
            else:
                self.actual_start_jd[kw] = self.user_start
                print(f"京东 {kw}: 无断点，从第 {self.user_start} 页开始")
            prog_tb = self._load_progress(kw, '淘宝')
            if prog_tb is not None:
                self.actual_start_tb[kw] = prog_tb + 1
                print(f"淘宝 {kw}: 断点 {prog_tb}，从第 {prog_tb + 1} 页开始")
            else:
                self.actual_start_tb[kw] = self.user_start
                print(f"淘宝 {kw}: 无断点，从第 {self.user_start} 页开始")
    # ---------- 进度管理 ----------
    def _progress_file(self, keyword, platform):
        return os.path.join(self.progress_dir, f'progress_{keyword}_{platform}.txt')
    def _load_progress(self, keyword, platform):
        path = self._progress_file(keyword, platform)
        if os.path.exists(path):
            try:
                with open(path, 'r') as f:
                    return int(f.read().strip())
            except:
                pass
        return None
    def _save_progress(self, keyword, platform, page):
        path = self._progress_file(keyword, platform)
        current = self._load_progress(keyword, platform)
        if current is not None and page <= current:
            return
        with open(path, 'w') as f:
            f.write(str(page))
    def closed(self, reason):
        print("===== 最终断点信息 =====")
        for kw in self.keywords:
            for platform in ('京东', '淘宝'):
                prog = self._load_progress(kw, platform)
                if prog is not None:
                    print(f"{platform} {kw} 最终断点: 第 {prog} 页")
                else:
                    print(f"{platform} {kw} 无断点")
    # ---------- 爬虫流程 ----------
    def start_requests(self):
        # 京东：不通过 Scrapy Request，直接在线程中启动浏览器抓取
        for keyword in self.keywords:
            start = self.actual_start_jd[keyword]
            if start <= self.end_page:
                # 在线程中执行京东抓取（避免阻塞 Scrapy 的 reactor）
                d = threads.deferToThread(self._jd_crawl_keyword, keyword, start, self.end_page)
                d.addCallback(self._jd_crawl_done, keyword)
        # 淘宝：保持原有 Request 方式（因为淘宝对 HTTP 请求容忍度较高）
        for keyword in self.keywords:
            tb_url = f"https://s.taobao.com/search?q={quote(keyword)}"
            start_tb = self.actual_start_tb[keyword]
            if start_tb <= self.end_page:
                for page in range(start_tb, self.end_page + 1):
                    yield scrapy.Request(url=tb_url, callback=self.parse_tb_page,
                                         meta={'keyword': keyword, 'page': page, 'platform': '淘宝'},
                                         dont_filter=True)
    # ==================== 京东（完全使用浏览器，不依赖 Scrapy Request） ====================
    def _jd_crawl_keyword(self, keyword, start_page, end_page):
        """在线程中直接使用浏览器抓取京东所有页面（类似独立脚本）"""
        try:
            # 创建一个持久标签页
            search_url = f"https://search.jd.com/Search?keyword={quote(keyword)}&enc=utf-8&psort=3"
            tab = self.browser.new_tab(search_url)
            # 等待页面加载并检测验证
            time.sleep(random.uniform(5, 10))
            if 'risk_handler' in tab.url or '验证' in tab.title:
                print(f"检测到京东验证页面，请手动处理！URL: {tab.url}")
                input("请在浏览器中完成验证后，按回车键继续...")
                time.sleep(3)
            # 如果需要跳转到起始页
            if start_page > 1:
                self._jd_goto_page(tab, start_page)
            # 循环抓取每一页
            for page in range(start_page, end_page + 1):
                if page != start_page:
                    # 点击下一页
                    self._jd_click_next(tab)
                products = self._jd_extract_current_page(tab, keyword, page)
                # 将商品数据 yield 回 Scrapy（通过回调，需要特殊处理）
                # 为了简单，这里直接保存到 CSV 并更新断点，不经过 Pipeline
                if products:
                    self._save_jd_products(products, keyword)
                self._save_progress(keyword, '京东', page)
                print(f"京东 {keyword} 第{page}页保存成功")
                if page < end_page:
                    time.sleep(random.uniform(15, 30))
            tab.close()
            return True
        except Exception as e:
            print(f"京东抓取失败 [{keyword}]: {e}")
            return False

    def _jd_goto_page(self, tab, target_page):
        """跳转到指定页码（使用输入框跳转）"""
        try:
            input_elem = tab.ele('._pagination_toPageNum_1gv36_71').ele('tag:input')
            input_elem.input(f'{target_page}')
            input_elem.input(Keys.ENTER)
            time.sleep(random.uniform(8, 15))
            tab.scroll.to_bottom()
            time.sleep(random.uniform(2, 5))
        except Exception as e:
            print(f"跳转到第{target_page}页失败: {e}")

    def _jd_click_next(self, tab):
        """点击下一页按钮"""
        try:
            next_btn = tab.ele('._pagination_next_1gv36_8', timeout=5)
            if next_btn:
                next_btn.click(by_js=True)
                time.sleep(random.uniform(8, 15))
                # 随机滚动
                for _ in range(random.randint(2, 5)):
                    tab.scroll.down(random.randint(300, 800))
                    time.sleep(random.uniform(0.5, 1.5))
                tab.scroll.to_bottom()
                time.sleep(random.uniform(2, 5))
            else:
                # 降级：找不到下一页按钮，尝试输入页码
                current_url = tab.url
                match = re.search(r'&page=(\d+)', current_url)
                if match:
                    current_page = int(match.group(1))
                    self._jd_goto_page(tab, current_page + 1)
        except Exception as e:
            print(f"点击下一页失败: {e}")

    def _jd_extract_current_page(self, tab, keyword, page):
        """从当前标签页提取商品信息"""
        try:
            time.sleep(random.uniform(3, 7))
            tab.scroll.to_bottom()
            time.sleep(random.uniform(3, 7))
            lis = tab.eles('._wrapper_qmgi3_3 _wrapper_new_qmgi3_3 plugin_goodsCardWrapper _row_6_qmgi3_34')
            retry = 3
            while len(lis) < 50 and retry > 0:
                print(f"京东 {keyword} 第{page}页获取到{len(lis)}条，刷新")
                tab.refresh()
                time.sleep(random.uniform(10, 15))
                tab.scroll.to_bottom()
                time.sleep(random.uniform(3, 7))
                lis = tab.eles('._wrapper_qmgi3_3 _wrapper_new_qmgi3_3 plugin_goodsCardWrapper _row_6_qmgi3_34')
                retry -= 1
            if len(lis) < 50:
                print(f"三次刷新后京东 {keyword} 第{page}页商品依旧不足50，跳过")
                return []
            print(f"京东 {keyword} 第{page}页有{len(lis)}条数据")
            products = []
            for li in lis:
                try:
                    item_id_sku = li.attr('data-sku')
                    url = 'https://item.jd.com/' + item_id_sku + '.html?'
                    title = li.ele('._newStyle_1k2fi_39').text
                    last_price = extract_numbers(li.ele('._yen_65r2s_18').text)
                    f_elem = li.ele('._gray_65r2s_69')
                    b_elem = li.ele('._subsidy_65r2s_58')
                    if not (f_elem or b_elem):
                        first_price = last_price
                    elif f_elem:
                        first_price = extract_numbers(f_elem.text)
                    else:
                        first_price = last_price + extract_numbers(b_elem.text)
                    s={
                        'category': keyword,
                        'platform': '京东',
                        'url': url,
                        'item_id/sku': item_id_sku,
                        'title': title,
                        'original_price': first_price,
                        'final_price': last_price,
                        'date': date.today().strftime("%Y-%m-%d"),
                    }
                    products.append(s)
                except Exception as e:
                    print(f"京东商品提取出错: {e}")
            return products
        except Exception as e:
            print(f"京东抓取第{page}页出错: {e}")
            return []

    def _save_jd_products(self, products, keyword):
        """直接保存京东商品到 CSV（绕过 Scrapy Pipeline）"""
        if not products:
            return
        import csv
        base_dir = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
        data_dir = os.path.join(base_dir, 'data', 'initial')
        os.makedirs(data_dir, exist_ok=True)
        filepath = os.path.join(data_dir, f'{keyword}_京东_initial.csv')
        file_exists = os.path.isfile(filepath)
        with open(filepath, 'a', newline='', encoding='utf-8-sig') as f:
            writer = csv.DictWriter(f,
                                    fieldnames=['种类', 'url', 'item_id/sku', '标题', '原价', '到手价', '日期'])
            if not file_exists:
                writer.writeheader()
            for row in products:
                writer.writerow(row[1:])
    def _jd_crawl_done(self, success, keyword):
        if success:
            print(f"京东关键词 {keyword} 抓取完成")
        else:
            print(f"京东关键词 {keyword} 抓取失败")
    # ==================== 淘宝（完全保持不变） ====================
    def parse_tb_page(self, response):
        keyword = response.meta['keyword']
        page = response.meta['page']
        d = threads.deferToThread(self._fetch_tb_page, response.url, keyword, page)
        d.addCallback(self._handle_tb_page, keyword, page)
        return d

    def _fetch_tb_page(self, url, keyword, page):
        tab = self.browser.new_tab(url)
        time.sleep(random.uniform(10, 15))
        try:
            tab.ele(".next-tabs-tab active customTabItem--cSF7eEGH ").click(by_js=True)#按销量排序
            time.sleep(random.uniform(3, 10))
            if page != 1:
                input_elem = tab.ele('.next-input next-medium next-pagination-jump-input').ele('tag:input')
                input_elem.input(f'{page}')
                input_elem.input(Keys.ENTER)
                time.sleep(random.uniform(3, 5))
                tab.scroll.to_bottom()
                time.sleep(random.uniform(5, 10))
            time.sleep(random.uniform(5, 10))
            lis = tab.eles(
                '.tbpc-col search-content-col tbpc-col-lg-12 tbpc-col-xl-12 tbpc-col-xxl-10 tbpc-col-xxxl-col_7 tbpc-col-xxxxl-col_7 tbpc-col-xxxxxl-col_7 tbpc-col tbpc-col-horizon-8 search-content-col tbpc-col-lg-12 tbpc-col-xl-12 tbpc-col-xxl-10 tbpc-col-xxxl-col_7 tbpc-col-xxxxl-col_7 tbpc-col-xxxxxl-col_7')
            retry = 3
            while len(lis) < 40 and retry > 0:
                print(f"淘宝 {keyword} 第{page}页获取到{len(lis)}条，少于40，刷新")
                tab.refresh()
                time.sleep(random.uniform(5, 10))
                tab.scroll.to_bottom()
                time.sleep(random.uniform(3, 5))
                lis = tab.eles(
                    '.tbpc-col search-content-col tbpc-col-lg-12 tbpc-col-xl-12 tbpc-col-xxl-10 tbpc-col-xxxl-col_7 tbpc-col-xxxxl-col_7 tbpc-col-xxxxxl-col_7 tbpc-col tbpc-col-horizon-8 search-content-col tbpc-col-lg-12 tbpc-col-xl-12 tbpc-col-xxl-10 tbpc-col-xxxl-col_7 tbpc-col-xxxxl-col_7 tbpc-col-xxxxxl-col_7')
                retry -= 1
            if len(lis) < 40 and retry == 0:
                print(f"淘宝 {keyword} 第{page}页刷新3次后仍少于40条，放弃该页")
                return []
            print(f"淘宝 {keyword} 第{page}页有{len(lis)}条数据")
            products = []
            for li in lis:
                try:
                    a = li.ele("tag:a")
                    if not a:
                        continue
                    url = a.attr("href")
                    item_id_sku = a.attr("id")[8:]
                    i_price = li.ele(".priceInt--yqqZMJ5a").text
                    f_price = li.ele(".priceFloat--XpixvyQ1").text
                    if f_price:
                        price = int(i_price) + float(f_price)
                    else:
                        price = int(i_price)
                    title = li.ele(".title--ASSt27UY ").attr("title")
                    s={
                        'platform': '淘宝',
                        'category': keyword,
                        'url': url if url.startswith('http') else 'https:' + url,
                        'item_id_sku': item_id_sku,
                        'title': title,
                        'original_price': None,#淘宝商品列表页无淘宝原价
                        'final_price': price,
                        'date': date.today().strftime("%Y-%m-%d"),
                    }
                    products.append(s)
                except Exception as e:
                    print(f"淘宝商品提取出错: {e}")
            time.sleep(random.uniform(3, 7))
            return products
        finally:
            tab.close()

    def _handle_tb_page(self, products, keyword, page):
        for p in products:
            yield p
        self._save_progress(keyword, '淘宝', page)
        print(f"淘宝 {keyword} 第{page}页保存成功，断点更新为 {page}")