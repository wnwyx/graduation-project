# price_monitor/utils/login_helper.py
import time

def wait_for_login(page, platform, timeout=300):
    """等待用户手动登录京东或淘宝"""
    print(f"正在检测{platform}登录状态...")
    start_time = time.time()
    while time.time() - start_time < timeout:
        if platform == 'jd':
            # 京东登录检测
            if "登录" not in page.title and "passport" not in page.url:
                try:
                    user_elem = page.ele('css:.nickname', timeout=2)
                    if user_elem:
                        print(f"京东登录成功，用户：{user_elem.text}")
                        return True
                except:
                    pass
        elif platform == 'taobao':
            # 淘宝登录检测
            if 'login.taobao.com' not in page.url and 'passport' not in page.url:
                try:
                    user_elem = page.ele('css:.site-nav-user .site-nav-login-info-nick', timeout=2)
                    if user_elem and user_elem.text not in ['亲，请登录', '登录']:
                        print(f"淘宝登录成功，用户：{user_elem.text}")
                        return True
                except:
                    pass
        print("等待登录中...")
        time.sleep(2)
    print("登录超时")
    return False