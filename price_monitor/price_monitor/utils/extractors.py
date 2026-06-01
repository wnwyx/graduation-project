# price_monitor/utils/extractors.py
import re
from DrissionPage.common import Keys

def extract_numbers(text):
    """从字符串提取数字"""
    match = re.search(r'[\d.]+', str(text))
    return float(match.group()) if match else 0

def extract_jd_products(page, category):
    """京东列表页商品提取（适配您 crawler_init.py 中的逻辑）"""
    products = []
    # 假设 page 是当前页的标签页对象
    lis = page.eles('._wrapper_1x599_3 plugin_goodsCardWrapper _row_6_1x599_13')
    for li in lis:
        sku = li.attr('data-sku')
        url = f'https://item.jd.com/{sku}.html?'
        title = li.ele('._text_1g56m_31').text
        last_price = extract_numbers(li.ele('._price_d0rf6_14').text)
        f_price_elem = li.ele('._gray_d0rf6_61')
        by_cut_elem = li.ele('._subsidy_d0rf6_50')
        if not (f_price_elem or by_cut_elem):
            first_price = last_price
        elif f_price_elem:
            first_price = extract_numbers(f_price_elem.text)
        else:
            first_price = last_price + extract_numbers(by_cut_elem.text)

        products.append({
            '平台': '京东',
            '种类': category,
            'url': url,
            'sku': sku,
            'title': title,
            'original_price': first_price,
            'final_price': last_price,
            'date': None,   # 由调用方填充
        })
    return products

def extract_taobao_products(page, category):
    """淘宝列表页商品提取（适配您 tb_initial.py 中的逻辑）"""
    products = []
    lis = page.eles(
        '.tbpc-col search-content-col tbpc-col-lg-12 tbpc-col-xl-12 tbpc-col-xxl-10 tbpc-col-xxxl-col_7 tbpc-col-xxxxl-col_7 tbpc-col-xxxxxl-col_7 tbpc-col tbpc-col-horizon-8 search-content-col tbpc-col-lg-12 tbpc-col-xl-12 tbpc-col-xxl-10 tbpc-col-xxxl-col_7 tbpc-col-xxxxl-col_7 tbpc-col-xxxxxl-col_7')
    m = 3
    while len(lis) < 40 and m > 0:
        page.refresh()
        print(f"第{count}页获取到{len(lis)}条商品信息,少于设定值，刷新")
        m -= 1
        time.sleep(10)
        page.scroll.to_bottom()
        time.sleep(5)
        lis = page.eles(
            '.tbpc-col search-content-col tbpc-col-lg-12 tbpc-col-xl-12 tbpc-col-xxl-10 tbpc-col-xxxl-col_7 tbpc-col-xxxxl-col_7 tbpc-col-xxxxxl-col_7 tbpc-col tbpc-col-horizon-8 search-content-col tbpc-col-lg-12 tbpc-col-xl-12 tbpc-col-xxl-10 tbpc-col-xxxl-col_7 tbpc-col-xxxxl-col_7 tbpc-col-xxxxxl-col_7')
    if m == 0:
        print(f"在{keyword}搜素时，第{count}页刷新了三次，未完全刷新，请下次从这里继续")
        sys.exit()
    print(f"第{count}页获取到{len(lis)}条商品信息,开始提取信息")

    lis = page.eles('.tbpc-col.search-content-col.tbpc-col-lg-12.tbpc-col-xl-12.tbpc-col-xxl-10.tbpc-col-xxxl-col_7.tbpc-col-xxxxl-col_7.tbpc-col-xxxxxl-col_7.tbpc-col.tbpc-col-horizon-8.search-content-col.tbpc-col-lg-12.tbpc-col-xl-12.tbpc-col-xxl-10.tbpc-col-xxxl-col_7.tbpc-col-xxxxl-col_7.tbpc-col-xxxxxl-col_7')
    for li in lis:
        try:
            a = li.ele("tag:a")
            url = a.attr("href")
            item_id = a.attr("id")[8:]  # 假设 id="item_id_xxxxxx"
        except:
            continue
        i_price = li.ele(".priceInt--yqqZMJ5a").text
        f_price = li.ele(".priceFloat--XpixvyQ1").text
        if f_price:
            price = int(i_price) + float(f_price)
        else:
            price = int(i_price)
        title = li.ele(".title--ASSt27UY").attr("title")
        products.append({
            'platform': '淘宝',
            'category': category,
            'url': url,
            'item_id': item_id,
            'title': title,
            'original_price': None,   # 淘宝初始页无原价
            'final_price': price,
            'date': None
        })
    return products

def fetch_price_from_detail(tab, platform):
    """从商品详情页提取价格（用于每日爬虫）"""
    try:
        tab.wait(5)   # 等待页面加载
        if platform == 'jd':
            # 京东价格选择器
            price_elem = tab.ele('.p-price .price')
            if not price_elem:
                price_elem = tab.ele('.price.J-p-')
            price = extract_numbers(price_elem.text) if price_elem else None
            original_elem = tab.ele('.p-price .price-old') or tab.ele('.origin-price')
            original_price = extract_numbers(original_elem.text) if original_elem else None
            return price, original_price
        elif platform == 'taobao':
            # 淘宝价格选择器
            price_elem = tab.ele('.tm-price')
            if not price_elem:
                price_elem = tab.ele('.J_originalPrice')
            price = extract_numbers(price_elem.text) if price_elem else None
            original_elem = tab.ele('.J_originalPrice') or tab.ele('.tm-price-old')
            original_price = extract_numbers(original_elem.text) if original_elem else None
            return price, original_price
    except Exception as e:
        print(f"价格提取失败: {e}")
        return None, None
    return None, None