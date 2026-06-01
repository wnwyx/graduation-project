# browser_server.py
import os
import time
import json
import random
import requests
from DrissionPage import ChromiumPage, ChromiumOptions


def test_proxy(proxy_str, timeout=10):
    """测试代理是否可用"""
    proxies = {'http': proxy_str, 'https': proxy_str}
    test_urls = ['https://www.taobao.com', 'https://www.jd.com']
    try:
        for test_url in test_urls:
            response = requests.get(test_url, proxies=proxies, timeout=timeout)
            if response.status_code != 200:
                return False
        return True
    except Exception:
        return False


def load_proxy():
    """从 proxies.txt 加载并测试代理（与原来相同）"""
    proxy_file = os.path.join(os.path.dirname(__file__), 'proxies.txt')
    if not os.path.exists(proxy_file):
        print("未找到 proxies.txt 文件，将不使用代理。")
        return None
    try:
        with open(proxy_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except json.JSONDecodeError:
        print("代理文件格式错误")
        return None
    proxy_list = data.get('data', {}).get('proxy_list')
    if not isinstance(proxy_list, list) or len(proxy_list) == 0:
        print("代理列表中无有效代理")
        return None
    random.shuffle(proxy_list)
    while proxy_list:
        item = proxy_list[0]
        ip = item.get('ip')
        port = item.get('port')
        if not ip or not port:
            proxy_list.pop(0)
            continue
        proxy_str = f"http://{ip}:{port}"
        print(f"正在测试代理: {proxy_str}")
        if test_proxy(proxy_str):
            print(f"代理可用: {proxy_str}")
            return proxy_str
        else:
            print(f"代理不可用，删除: {proxy_str}")
            proxy_list.pop(0)
    print("所有代理均不可用")
    return None


def start_browser():
    user_input = input("请输入调试端口（直接回车使用默认9222，输入0随机生成）: ").strip()
    if user_input == "0":
        port = 9000 + (os.getpid() % 1000)
    elif user_input == "":
        port = 9222
    else:
        port = int(user_input)
    co = ChromiumOptions()
    co.set_local_port(port)
    # 代理
    proxy = load_proxy()
    if proxy:
        co.set_proxy(proxy)
    # ========== 反指纹配置（增强）==========
    co.set_argument('--disable-blink-features=AutomationControlled')
    co.set_argument('--window-size=1920,1080')
    co.set_argument('--lang=zh-CN')
    # 固定一个真实的 Chrome UA
    co.set_user_agent(
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36')
    co.set_pref('intl.accept_languages', 'zh-CN,zh;q=0.9')
    co.set_pref('timezone', 'Asia/Shanghai')
    # 禁用自动化相关功能
    co.set_argument('--disable-default-apps')
    co.set_argument('--disable-extensions')
    co.set_argument('--disable-component-extensions-with-background-pages')
    co.set_argument('--disable-features=TranslateUI,BlinkGenPropertyTrees')
    co.set_argument('--disable-sync')
    co.set_argument('--metrics-recording-only')
    co.set_argument('--disable-notifications')
    co.set_argument('--disable-popup-blocking')
    co.set_argument('--disable-background-networking')
    co.set_argument('--disable-background-timer-throttling')
    co.set_argument('--disable-backgrounding-occluded-windows')
    co.set_argument('--disable-breakpad')
    co.set_argument('--disable-client-side-phishing-detection')
    co.set_argument('--disable-component-update')
    co.set_argument('--disable-domain-reliability')
    co.set_argument('--disable-hang-monitor')
    co.set_argument('--disable-ipc-flooding-protection')
    co.set_argument('--disable-prompt-on-repost')
    co.set_argument('--disable-renderer-backgrounding')
    co.set_argument('--no-crash-upload')
    co.set_argument('--no-default-browser-check')
    co.set_argument('--no-first-run')
    co.set_argument('--no-pings')
    co.set_argument('--no-service-autorun')
    co.set_argument('--password-store=basic')
    co.set_argument('--use-mock-keychain')
    # =====================================
    user_data_dir = f'./user_data/instance_{port}'
    os.makedirs(user_data_dir, exist_ok=True)
    co.set_user_data_path(user_data_dir)
    # 启动浏览器
    page = ChromiumPage(addr_or_opts=co)
    # ========== 注入 Stealth 脚本（关键） ==========
    stealth_js = """
    (() => {
        // 隐藏 webdriver
        Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
        // 修改 plugins
        Object.defineProperty(navigator, 'plugins', {
            get: () => {
                const plugins = [
                    {name: 'Chrome PDF Plugin', filename: 'internal-pdf-viewer', description: 'Portable Document Format'},
                    {name: 'Chrome PDF Viewer', filename: 'mhjfbmdgcfjbbpaeojofohoefgiehjai', description: ''},
                    {name: 'Native Client', filename: 'internal-nacl-plugin', description: ''}
                ];
                plugins.length = 3;
                plugins.item = (i) => plugins[i];
                plugins.namedItem = (name) => plugins.find(p => p.name === name);
                return plugins;
            }
        });
        // 修改 languages
        Object.defineProperty(navigator, 'languages', {get: () => ['zh-CN', 'zh', 'en']});
        Object.defineProperty(navigator, 'language', {get: () => 'zh-CN'});
        // 添加 chrome 对象
        window.chrome = {
            runtime: {},
            loadTimes: function() {},
            csi: function() {},
            app: {}
        };
        // 修改 permissions
        const originalQuery = navigator.permissions.query;
        navigator.permissions.query = (params) => (
            params.name === 'notifications' ?
                Promise.resolve({state: Notification.permission}) :
                originalQuery(params)
        );
        // 修改 canvas 指纹（添加噪声）
        const getImageData = HTMLCanvasElement.prototype.getImageData;
        HTMLCanvasElement.prototype.getImageData = function(x, y, w, h) {
            const imageData = getImageData.call(this, x, y, w, h);
            for (let i = 0; i < imageData.data.length; i += 100) {
                imageData.data[i] = imageData.data[i] ^ 1;
            }
            return imageData;
        };
        // 硬件并发数
        Object.defineProperty(navigator, 'hardwareConcurrency', {get: () => 8});
        Object.defineProperty(navigator, 'deviceMemory', {get: () => 8});
        Object.defineProperty(navigator, 'maxTouchPoints', {get: () => 0});
        // 屏幕分辨率
        Object.defineProperty(screen, 'width', {get: () => 1920});
        Object.defineProperty(screen, 'height', {get: () => 1080});
        Object.defineProperty(screen, 'availWidth', {get: () => 1920});
        Object.defineProperty(screen, 'availHeight', {get: () => 1040});
        // WebGL 指纹伪装
        const getParameter = WebGLRenderingContext.prototype.getParameter;
        WebGLRenderingContext.prototype.getParameter = function(parameter) {
            const UNMASKED_VENDOR_WEBGL = 0x9245;
            const UNMASKED_RENDERER_WEBGL = 0x9246;
            if (parameter === UNMASKED_VENDOR_WEBGL) return 'Intel Inc.';
            if (parameter === UNMASKED_RENDERER_WEBGL) return 'Intel Iris OpenGL Engine';
            return getParameter.call(this, parameter);
        };
    })();
    """
    page.run_cdp('Page.addScriptToEvaluateOnNewDocument', source=stealth_js)
    # =============================================

    page.get('https://www.taobao.com')
    page.new_tab('https://www.jd.com')
    print(f"浏览器已启动，调试端口 {port}")

    port_file = os.path.join(os.path.dirname(__file__), 'browser_port.json')
    with open(port_file, 'w') as f:
        json.dump({'port': port}, f)
    print(f"端口信息已保存至 {port_file}")

    print("请手动登录京东和淘宝，登录完成后按回车继续...")
    input()

    try:
        while True:
            time.sleep(10)
    except KeyboardInterrupt:
        print("关闭浏览器...")
        page.quit()
        if os.path.exists(port_file):
            os.remove(port_file)


if __name__ == '__main__':
    start_browser()