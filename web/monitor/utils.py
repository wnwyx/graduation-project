from django.apps import apps
from decimal import Decimal
import statistics


def analyze_price_trend(price_records):
    """
    根据商品的历史价格记录（按日期升序的 QuerySet），返回分析报告字典。
    """
    if price_records.count() < 3:
        return {'conclusion': '数据不足', 'score': 0, 'details': {'reason': '历史价格记录少于3条，无法分析'}}

    # 提取到手价序列
    prices = [float(record.current_price) for record in price_records]

    # ----- 1. 历史价格对比（促销价 vs 前30日均价）-----
    current_price = prices[-1]
    history_prices = prices[:-1]
    avg_price = statistics.mean(history_prices) if history_prices else current_price
    price_ratio = (current_price - avg_price) / avg_price
    if price_ratio <= -0.1:
        history_score = 100
    elif price_ratio <= 0:
        history_score = 60
    else:
        history_score = 0

    # ----- 2. 改进的先涨后降检测（简化版）-----
    def detect_raise_then_cut(price_series, raise_th=0.10, cut_th=0.05, window=30):
        n = len(price_series)
        if n < 5:
            return False, 0, 0
        max_rise = 0
        max_cut = 0
        found = False
        for i in range(1, n - 1):
            start = max(0, i - window)
            low_before = min(price_series[start:i + 1])
            if low_before <= 0:
                continue
            rise = (price_series[i] - low_before) / low_before
            if rise < raise_th:
                continue
            end = min(n, i + window + 1)
            low_after = min(price_series[i:end])
            if price_series[i] <= 0:
                continue
            cut = (price_series[i] - low_after) / price_series[i]
            if cut < cut_th:
                continue
            if rise > max_rise:
                max_rise = rise
                max_cut = cut
                found = True
        return found, max_rise, max_cut
    has_raise_cut, max_rise, max_cut = detect_raise_then_cut(prices)
    if has_raise_cut:
        # 存在先涨后降
        fake_score = min(100, (max_rise / max_cut) * 100) if max_cut > 0 else 100
        deduction = min(40, int(fake_score * 0.4))
        detect_score = 100 - deduction
        conclusion = '先涨后降'
    else:
        detect_score = 100
        # 判断近期趋势
        if len(prices) >= 3 and prices[-1] > prices[-2] > prices[-3]:
            conclusion = '涨价不宜现在入手'
        else:
            conclusion = '真实降价' if price_ratio < -0.05 else '价格平稳'
    # ----- 3. 综合评分 -----
    total_score = history_score * 0.4 + detect_score * 0.35 + 100 * 0.25
    total_score = min(100, max(0, total_score))
    if total_score < 60 and conclusion not in ['先涨后降']:
        conclusion = '涨价不宜现在入手'

    return {
        'conclusion': conclusion,
        'score': round(total_score, 1),
        'details': {
            'current_price': current_price,
            'avg_price_30d': round(avg_price, 2),
            'price_ratio': round(price_ratio * 100, 2),
            'history_score': history_score,
            'detect_score': detect_score,
            'suspicious_events': [] if not has_raise_cut else [(max_rise, max_cut)],
        }
    }
def get_model_by_category_platform(category, platform, table_type):
    model_name = f"{category.capitalize()}{platform.capitalize()}{table_type.capitalize()}"
    return apps.get_model('monitor', model_name)