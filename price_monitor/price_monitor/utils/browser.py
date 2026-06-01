# price_monitor/utils/browser.py
from DrissionPage import ChromiumPage

class SharedBrowser:
    _instance = None
    _page = None

    def __new__(cls, addr='127.0.0.1:9222'):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance.addr = addr
            cls._instance._connect()
        return cls._instance

    def _connect(self):
        """连接到已运行的浏览器"""
        self._page = ChromiumPage(addr_or_opts=self.addr)

    def get_page(self):
        """返回共享的 ChromiumPage 对象"""
        return self._page

    def new_tab(self, url):
        """新建标签页"""
        return self._page.new_tab(url)

    def close(self):
        """关闭连接（但不关闭浏览器）"""
        if self._page:
            self._page.quit()