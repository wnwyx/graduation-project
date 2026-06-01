import csv
import os
from scrapy.exceptions import DropItem
from price_monitor.items import DailyItem

class InitialPipeline:
    def open_spider(self, spider):
        self.base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.data_dir = os.path.join(self.base_dir, 'data','initial')
        os.makedirs(self.data_dir, exist_ok=True)
        self.files = {}          # 按 (category, platform) 缓存文件
        self.seen_ids = set()    # 用于记录已处理的 (platform, item_id_sku)
        self.duplicate_count = 0 # 重复计数

    def close_spider(self, spider):
        for f in self.files.values():
            f.close()
        print(f"去重统计：共接收 {len(self.seen_ids) + self.duplicate_count} 个商品，"
                           f"唯一商品 {len(self.seen_ids)} 个，重复丢弃 {self.duplicate_count} 个")

    def _get_writer(self, category, platform):
        key = (category, platform)
        if key not in self.files:
            if platform=="京东":
                platform='jd'
            else:
                platform='tb'
            filename = f"{category}_{platform}_initial.csv"
            filepath = os.path.join(self.data_dir, filename)
            f = open(filepath, 'a', newline='', encoding='utf-8-sig')
            self.files[key] = f
            writer = csv.DictWriter(f, fieldnames=['种类', 'url', 'item_id/sku', '标题', '原价', '到手价', '日期'])
            if f.tell() == 0:
                writer.writeheader()
            self.files[key].writer = writer
        return self.files[key].writer

    def process_item(self, item, spider):
        if 'title' not in item:
            return item
        # 去重键：平台 + 商品ID
        platform = item.get('platform')
        item_id = item.get('item_id_sku')
        if item_id:
            key = (platform, item_id)
            if key in self.seen_ids:
                self.duplicate_count += 1
                raise DropItem(f"重复商品: {item_id} {item.get('url')}")
            else:
                self.seen_ids.add(key)
        else:
            # 若商品缺少 item_id_sku，则无法去重，可选择保留（此处保留并记录警告）
            spider.logger.warning(f"商品缺少 item_id_sku，无法去重: {item.get('url')}")

        # 写入 CSV
        writer = self._get_writer(item['category'], item['platform'])
        row = {
            '种类': item['category'],
            'url': item['url'],
            'item_id/sku': item.get('item_id_sku', ''),
            '标题': item['title'],
            '原价': item['original_price'],
            '到手价': item['final_price'],
            '日期': item['date'],
        }
        writer.writerow(row)
        return item


class DailyPipeline:
    def open_spider(self, spider):
        self.base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.daily_dir = os.path.join(self.base_dir, 'data', 'daily')
        os.makedirs(self.daily_dir, exist_ok=True)
        self.files = {}
        self.seen_ids = set()
        self.duplicate_count = 0       # 重复计数

    def close_spider(self, spider):
        for f in self.files.values():
            f.close()
        print(f"去重统计：共接收 {len(self.seen_ids) + self.duplicate_count} 个商品，"
              f"唯一商品 {len(self.seen_ids)} 个，重复丢弃 {self.duplicate_count} 个")

    def _get_writer(self, category, platform):
        key = (category, platform)
        if key not in self.files:
            filename = f"{category}_{platform}_daily.csv"
            filepath = os.path.join(self.daily_dir, filename)
            f = open(filepath, 'a', newline='', encoding='utf-8-sig')
            self.files[key] = f
            writer = csv.DictWriter(f, fieldnames=['url', 'item_id/sku', '原价', '现价', '抓取时间'])
            if f.tell() == 0:
                writer.writeheader()
            self.files[key].writer = writer
        return self.files[key].writer

    def process_item(self, item, spider):
        if isinstance(item, DailyItem):
            date_str = item['crawl_time'][:10]
            key = (item['platform'], item['item_id'], date_str)
            if key in self.seen_ids:
                self.duplicate_count += 1
                raise DropItem(f"重复数据: {key}")
            self.seen_ids.add(key)

            writer = self._get_writer(item['category'], item['platform'])
            row = {
                'url': item['url'],
                'item_id/sku': item['item_id'],
                '原价': item['original_price'],
                '现价': item['price'],
                '抓取时间': item['crawl_time']
            }
            writer.writerow(row)
        return item