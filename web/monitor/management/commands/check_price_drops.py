# monitor/management/commands/check_price_drops.py
from django.core.management.base import BaseCommand
from django.core.mail import send_mail
from django.contrib.auth.models import User
from monitor.models import Follow
from monitor.utils import get_model_by_category_platform, analyze_price_trend

class Command(BaseCommand):
    help = '检查关注商品的价格趋势，对真实降价的商品发送邮件通知'

    def handle(self, *args, **options):
        users = User.objects.filter(follow__isnull=False).distinct()
        for user in users:
            alerts = []
            seen_keys = set()  # 用于去重，避免同一商品重复发送（防止关注表有多条记录）
            for follow in user.follow_set.all():
                category = follow.category
                platform = follow.platform
                sku = follow.sku
                key = f"{category}_{platform}_{sku}"
                if key in seen_keys:
                    self.stdout.write(self.style.WARNING(f'跳过重复关注: {key}'))
                    continue
                seen_keys.add(key)
                daily_model = get_model_by_category_platform(category, platform, 'daily')
                price_records = daily_model.objects.filter(sku=sku).order_by('date')
                if price_records.count() < 3:
                    self.stdout.write(self.style.WARNING(f'商品 {sku} 价格记录不足3条，跳过分析'))
                    continue
                # 调用价格趋势分析函数
                report = analyze_price_trend(price_records)
                conclusion = report.get('conclusion')
                score = report.get('score', 0)
                details = report.get('details', {})
                if conclusion == '真实降价':
                    latest = price_records.last()
                    previous = price_records[price_records.count()-2] if price_records.count() >= 2 else None
                    drop_rate = 0
                    if previous and latest.current_price < previous.current_price:
                        drop_rate = (previous.current_price - latest.current_price) / previous.current_price * 100
                    alerts.append({
                        'title': follow.product.title if follow.product else sku,
                        'new_price': latest.current_price,
                        'drop_rate': drop_rate,
                        'url': latest.url,
                        'score': score,
                    })
                    self.stdout.write(self.style.SUCCESS(f'商品 {sku} 为真实降价，将加入预警'))
                else:
                    self.stdout.write(f'商品 {sku} 结论为 {conclusion}，不发送预警')

            if alerts:
                subject = "【价格预警】您关注的商品真实降价了！"
                message_lines = []
                for alert in alerts:
                    drop_text = f"降幅：{alert['drop_rate']:.2f}%" if alert['drop_rate'] > 0 else "价格下降"
                    message_lines.append(
                        f"商品：{alert['title']}\n"
                        f"{drop_text}\n"
                        f"现价：{alert['new_price']}元\n"
                        f"真实折扣评分：{alert['score']}分\n"
                        f"链接：{alert['url']}"
                    )
                message = "\n\n".join(message_lines)
                try:
                    send_mail(
                        subject,
                        message,
                        None,  # 使用 DEFAULT_FROM_EMAIL
                        [user.email],
                        fail_silently=False,
                    )
                    self.stdout.write(self.style.SUCCESS(f'已发送真实降价预警邮件至 {user.email}，共 {len(alerts)} 条'))
                except Exception as e:
                    self.stdout.write(self.style.ERROR(f'发送邮件失败: {e}'))
        self.stdout.write(self.style.SUCCESS('降价检测完成'))