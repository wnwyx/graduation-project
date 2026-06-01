# price_monitor/items.py
import scrapy

class InitialItem(scrapy.Item):
    """初始商品信息"""
    platform = scrapy.Field()  # jd 或 taobao
    category = scrapy.Field()      # 种类
    url = scrapy.Field()           # 详情页网址
    item_id_sku = scrapy.Field()
    title = scrapy.Field()         # 标题
    original_price = scrapy.Field() # 原价
    final_price = scrapy.Field()   # 到手价
    date = scrapy.Field()          # 抓取日期
    # 以下为平台特定ID

class DailyItem(scrapy.Item):
    """每日价格"""
    url = scrapy.Field()           # 详情页网址
    platform = scrapy.Field()      # jd 或 taobao
    item_id = scrapy.Field()       # 京东 sku 或淘宝 id
    price = scrapy.Field()         # 现价
    original_price = scrapy.Field() # 原价
    crawl_time = scrapy.Field()    # 抓取时间
    category = scrapy.Field()      # 品类