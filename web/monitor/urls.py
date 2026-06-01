# monitor/urls.py
from django.urls import path
from . import views

app_name = 'monitor'

urlpatterns = [
    path('', views.index, name='index'),
    path('products/<str:category>/<str:platform>/', views.product_list, name='product_list'),
    path('products/<str:category>/', views.product_list, name='product_list_by_category'),
    path('delete/<str:category>/<str:platform>/<str:sku>/', views.delete_product, name='delete_product'),
    path('trend/<str:category>/<str:platform>/<str:sku>/', views.price_trend, name='price_trend'),
    path('search/', views.search, name='search'),
    path('register/', views.register, name='register'),
    path('login/', views.user_login, name='login'),
    path('logout/', views.user_logout, name='logout'),
    path('profile/', views.profile, name='profile'),
    path('follow/<str:category>/<str:platform>/<str:sku>/', views.follow_product, name='follow'),
    path('unfollow/<str:category>/<str:platform>/<str:sku>/', views.unfollow_product, name='unfollow'),
]