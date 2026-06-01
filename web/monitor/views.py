# monitor/views.py
import json
from decimal import Decimal
from django.http import JsonResponse
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.forms import AuthenticationForm
from django.db import ProgrammingError
from django.db.models import Q
from django.http import HttpResponseRedirect
from django.shortcuts import render, get_object_or_404, redirect
from django.urls import reverse

from .forms import RegisterForm
from .models import CATEGORIES, PLATFORMS, Follow
from .utils import get_model_by_category_platform,analyze_price_trend

# ---------- 主页 ----------
def index(request):
    discount_list = []
    seen_items = set()  # 用于去重 (category, platform, sku)

    for cat in CATEGORIES:
        for plat in PLATFORMS:
            try:
                daily_model = get_model_by_category_platform(cat, plat, 'daily')
                # 获取所有有价格记录的 SKU
                skus = daily_model.objects.values_list('sku', flat=True).distinct()
                for sku in skus:
                    # 去重键
                    key = (cat, plat, sku)
                    if key in seen_items:
                        continue
                    records = daily_model.objects.filter(sku=sku).order_by('-date')[:2]
                    if records.count() >= 2:
                        latest = records[0]
                        previous = records[1]
                        if previous.current_price > latest.current_price:
                            drop_rate = (previous.current_price - latest.current_price) / previous.current_price * 100
                            initial_model = get_model_by_category_platform(cat, plat, 'initial')
                            # 使用 .first() 避免重复，同时 sku 应唯一，但若重复仍取第一个
                            product = initial_model.objects.filter(sku=sku).first()
                            if product:
                                discount_list.append({
                                    'product': product,
                                    'drop_rate': float(drop_rate),
                                    'category': cat,
                                    'platform': plat,
                                })
                                seen_items.add(key)
            except ProgrammingError as e:
                if 'doesn\'t exist' in str(e):
                    continue
                else:
                    raise

    # 按降价幅度降序排序
    discount_list.sort(key=lambda x: x['drop_rate'], reverse=True)
    top_discount = discount_list[:10]

    # 分成两列显示
    items = []
    row = []
    for idx, item in enumerate(top_discount):
        row.append(item)
        if (idx + 1) % 2 == 0:
            items.append(row)
            row = []
    if row:
        items.append(row)

    context = {'items': items}
    return render(request, 'monitor/index.html', context)

# ---------- 商品列表页 ----------
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger

def product_list(request, category, platform=None):
    # ---------- 1. 获取关注的 SKU（未登录时为空）----------
    followed_skus = set()
    if request.user.is_authenticated:
        if platform is None:
            followed_skus = Follow.objects.filter(user=request.user, category=category).values_list('sku', flat=True)
        else:
            followed_skus = Follow.objects.filter(user=request.user, category=category, platform=platform).values_list('sku', flat=True)
        followed_skus = set(followed_skus)

    # ---------- 2. 收集商品列表 ----------
    products = []
    if platform is None:
        # 跨平台：遍历所有平台
        for plat in PLATFORMS:
            initial_model = get_model_by_category_platform(category, plat, 'initial')
            for product in initial_model.objects.all():
                product.platform = plat      # 动态添加平台属性
                products.append(product)
    else:
        # 单平台
        initial_model = get_model_by_category_platform(category, platform, 'initial')
        products = list(initial_model.objects.all())
        for product in products:
            product.platform = platform
    # ---------- 3. 分页处理 ----------
    paginator = Paginator(products, 50)   # 每页50条
    page = request.GET.get('page', 1)
    try:
        page_obj = paginator.page(page)
    except PageNotAnInteger:
        page_obj = paginator.page(1)
    except EmptyPage:
        page_obj = paginator.page(paginator.num_pages)

    context = {
        'page_obj': page_obj,               # 分页对象，包含当前页商品、页码信息等
        'current_category': category,
        'current_platform': platform,
        'categories': CATEGORIES,
        'platforms': PLATFORMS,
        'followed_skus': followed_skus,
    }
    return render(request, 'monitor/product_list.html', context)

# ---------- 删除商品（仅管理员）----------
@login_required
@user_passes_test(lambda u: u.is_staff or u.is_superuser)
def delete_product(request, category, platform, sku):
    if request.method == 'POST':
        initial_model = get_model_by_category_platform(category, platform, 'initial')
        daily_model = get_model_by_category_platform(category, platform, 'daily')
        product = get_object_or_404(initial_model, sku=sku)
        product.delete()
        daily_model.objects.filter(sku=sku).delete()
        Follow.objects.filter(category=category, platform=platform, sku=sku).delete()
        referer = request.META.get('HTTP_REFERER')
        if referer:
            return HttpResponseRedirect(referer)
        return redirect('monitor:index')
    return redirect('monitor:index')

# ---------- 价格趋势页 ----------
@login_required(login_url='monitor:login')  # 可选：未登录时跳转登录页
def price_trend(request, category, platform, sku):
    initial_model = get_model_by_category_platform(category, platform, 'initial')
    daily_model = get_model_by_category_platform(category, platform, 'daily')
    product = get_object_or_404(initial_model, sku=sku)
    price_records = daily_model.objects.filter(sku=sku).order_by('date')
    dates = [str(pr.date) for pr in price_records]
    original_prices = [float(pr.original_price) for pr in price_records]
    current_prices = [float(pr.current_price) for pr in price_records]
    # 判断当前用户是否已关注
    followed = False
    if request.user.is_authenticated:
        followed = Follow.objects.filter(user=request.user, category=category, platform=platform, sku=sku).exists()
    context = {
        'product': product,
        'category': category,
        'platform': platform,
        'dates': json.dumps(dates),
        'original_prices': json.dumps(original_prices),
        'current_prices': json.dumps(current_prices),
        'followed': followed,
    }
    return render(request, 'monitor/price_trend.html', context)
# ---------- 搜索 ----------
def search(request):
    query = request.GET.get('q', '').strip()
    if not query:
        return redirect('monitor:index')
    results = []
    for cat in CATEGORIES:
        for plat in PLATFORMS:
            try:
                initial_model = get_model_by_category_platform(cat, plat, 'initial')
                products = initial_model.objects.filter(
                    Q(title__icontains=query) |
                    Q(sku__icontains=query) |
                    Q(url__icontains=query)
                )
                for product in products:
                    results.append({
                        'product': product,
                        'category': cat,
                        'platform': plat,
                    })
            except ProgrammingError as e:
                if 'doesn\'t exist' in str(e):
                    continue
                else:
                    raise
    # 唯一结果直接跳转价格趋势页
    if len(results) == 1:
        item = results[0]
        return redirect('monitor:price_trend',
                        category=item['category'],
                        platform=item['platform'],
                        sku=item['product'].sku)
    # 多个结果或无结果 -> 展示搜索列表页
    # 构造关注集合：使用字符串 'category,platform,sku' 作为键，方便模板中直接判断
    followed_set = set()
    if request.user.is_authenticated:
        follows = Follow.objects.filter(user=request.user)
        for f in follows:
            key = f"{f.category},{f.platform},{f.sku}"
            followed_set.add(key)
    context = {
        'query': query,
        'results': results,
        'followed_set': followed_set,
    }
    return render(request, 'monitor/search_results.html', context)

# ---------- 用户认证 ----------
def register(request):
    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect('monitor:index')
    else:
        form = RegisterForm()
    return render(request, 'monitor/register.html', {'form': form})
def user_login(request):
    next_url = request.GET.get('next', '')
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            username = form.cleaned_data.get('username')
            password = form.cleaned_data.get('password')
            user = authenticate(username=username, password=password)
            if user is not None:
                login(request, user)
                if next_url:
                    return redirect(next_url)
                return redirect('monitor:index')
    else:
        form = AuthenticationForm()
    return render(request, 'monitor/login.html', {'form': form, 'next': next_url})

def user_logout(request):
    logout(request)
    return redirect('monitor:index')

@login_required
def profile(request):
    follows = Follow.objects.filter(user=request.user).order_by('-created_at')
    context = {'follows': follows}
    return render(request, 'monitor/profile.html', context)

# ---------- 关注操作 ----------
@login_required
def follow_product(request, category, platform, sku):
    if request.method == 'POST':
        Follow.objects.get_or_create(
            user=request.user,
            category=category,
            platform=platform,
            sku=sku
        )
    referer = request.META.get('HTTP_REFERER', reverse('monitor:product_list', args=[category, platform]))
    return redirect(referer)
# ---------- 取消关注操作 ----------
@login_required
def unfollow_product(request, category, platform, sku):
    if request.method == 'POST':
        Follow.objects.filter(
            user=request.user,
            category=category,
            platform=platform,
            sku=sku
        ).delete()
    referer = request.META.get('HTTP_REFERER', reverse('monitor:product_list', args=[category, platform]))
    return redirect(referer)


def price_trend(request, category, platform, sku):
    initial_model = get_model_by_category_platform(category, platform, 'initial')
    daily_model = get_model_by_category_platform(category, platform, 'daily')
    product = get_object_or_404(initial_model, sku=sku)
    price_records = daily_model.objects.filter(sku=sku).order_by('date')

    # 如果请求分析报告（例如 ?analyze=1）
    if request.GET.get('analyze') == '1':
        report = analyze_price_trend(price_records)
        return JsonResponse(report)

    # 原有渲染逻辑
    dates = [str(pr.date) for pr in price_records]
    original_prices = [float(pr.original_price) for pr in price_records]
    current_prices = [float(pr.current_price) for pr in price_records]
    followed = False
    if request.user.is_authenticated:
        followed = Follow.objects.filter(user=request.user, category=category, platform=platform, sku=sku).exists()
    context = {
        'product': product,
        'category': category,
        'platform': platform,
        'dates': json.dumps(dates),
        'original_prices': json.dumps(original_prices),
        'current_prices': json.dumps(current_prices),
        'followed': followed,
    }
    return render(request, 'monitor/price_trend.html', context)