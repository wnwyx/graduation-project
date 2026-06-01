# monitor/models.py
from django.db import models
from django.contrib.auth.models import User

# ---------- 常量定义 ----------
CATEGORIES = ['手机', '电脑', '耳机', '女装', '鞋子', '相机']
PLATFORMS = ['jd', 'tb']

# ---------- 抽象基类 ----------
class BaseInitial(models.Model):
    sku = models.CharField(max_length=100, primary_key=True, verbose_name='商品ID/SKU', db_column='item_id/sku')
    id = models.IntegerField(verbose_name='排序ID', db_column='id')  # 自增唯一，但不作为主键
    url = models.CharField(max_length=2000, verbose_name='商品链接', db_column='url')
    title = models.CharField(max_length=500, verbose_name='标题', db_column='标题')
    original_price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='原价', db_column='原价')
    current_price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='到手价', db_column='到手价')
    date = models.DateField(verbose_name='日期', db_column='日期')

    class Meta:
        abstract = True
        managed = False
        ordering = ['id']   # 按 id 排序，id 在数据库中是自增的

class BaseDaily(models.Model):
    id = models.AutoField(primary_key=True)
    sku = models.CharField(max_length=100, verbose_name='商品ID/SKU', db_column='item_id/sku')
    url = models.CharField(max_length=2000, verbose_name='商品链接', db_column='url')
    original_price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='原价', db_column='原价')
    current_price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='现价', db_column='现价')
    date = models.DateField(verbose_name='日期', db_column='日期')

    class Meta:
        abstract = True
        managed = False
        ordering = ['-date']
        unique_together = ('sku', 'date')
# ---------- 动态创建具体模型 ----------
for cat in CATEGORIES:
    for plat in PLATFORMS:
        init_model_name = f"{cat.capitalize()}{plat.capitalize()}Initial"
        init_table_name = f"{cat}_{plat}_initial"
        init_attrs = {
            '__module__': __name__,
            'Meta': type('Meta', (), {
                'db_table': init_table_name,
                'managed': False,
                'app_label': 'monitor',
                'ordering': ['id'],
            }),
        }
        globals()[init_model_name] = type(init_model_name, (BaseInitial,), init_attrs)

        daily_model_name = f"{cat.capitalize()}{plat.capitalize()}Daily"
        daily_table_name = f"{cat}_{plat}_daily"
        daily_attrs = {
            '__module__': __name__,
            'Meta': type('Meta', (), {
                'db_table': daily_table_name,
                'managed': False,
                'app_label': 'monitor',
                'ordering': ['-date'],
                'unique_together': ('sku', 'date'),
            }),
        }
        globals()[daily_model_name] = type(daily_model_name, (BaseDaily,), daily_attrs)

# ---------- 关注模型 ----------
class Follow(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, verbose_name='用户')
    category = models.CharField(max_length=20, choices=[(c, c) for c in CATEGORIES], verbose_name='品类')
    platform = models.CharField(max_length=2, choices=[(p, p) for p in PLATFORMS], verbose_name='平台')
    sku = models.CharField(max_length=100, verbose_name='商品ID/SKU')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'follow'
        unique_together = ('user', 'category', 'platform', 'sku')
        verbose_name = '关注'
        verbose_name_plural = '关注'

    def __str__(self):
        return f"{self.user.username} 关注 {self.category} {self.platform} {self.sku}"

    @property
    def product(self):
        from .utils import get_model_by_category_platform
        model = get_model_by_category_platform(self.category, self.platform, 'initial')
        try:
            return model.objects.get(sku=self.sku)
        except model.DoesNotExist:
            return None