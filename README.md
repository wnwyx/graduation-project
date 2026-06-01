# 多平台电商商品价格监控系统
## 项目简介

本项目是面向"虚假折扣"识别的多平台电商商品价格监控系统，支持淘宝、京东两大平台，覆盖手机、电脑、耳机、女装、鞋子、相机六个品类。系统具备以下核心功能：

- 商品价格每日自动采集与更新
- 历史价格趋势可视化（ECharts 折线图）
- "先涨后降"虚假折扣自动识别与评分
- 用户注册、登录、关注商品、个人中心
- 真实降价邮件预警（每日自动发送）
- 管理员商品删除功能

## 技术栈

- **后端框架**：Django 4.2
- **爬虫框架**：Scrapy + DrissionPage（浏览器自动化）
- **数据库**：MySQL 8.0
- **前端**：Bootstrap 5 + ECharts 5.4
- **定时任务**：Windows 任务计划程序（可扩展至 Linux cron）

---

## 安装与部署

### 1. 环境要求

- Python 3.10+
- MySQL 8.0+
- Windows 10/11（开发与测试环境）

### 2. 克隆项目

```bash
git clone https://github.com/yourusername/price-monitor.git
cd price-monitor
```

### 3. 创建并激活虚拟环境

```bash
conda create -n price_monitor python=3.10
conda activate price_monitor
```

### 4. 安装依赖包

```bash
pip install Django==4.2.29 Scrapy==2.13.4 DrissionPage==4.1.1.2 pandas==2.0.2 mysqlclient==2.2.0
```

### 5. 配置 MySQL 数据库

1. 登录 MySQL，创建数据库：

```sql
CREATE DATABASE price_monitor CHARACTER SET utf8mb4;
```

2. 修改项目 `settings.py` 中的数据库配置：

```python
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.mysql',
        'NAME': 'price_monitor',
        'USER': 'root',
        'PASSWORD': 'your_password',
        'HOST': '127.0.0.1',
        'PORT': '3306',
    }
}
```

### 6. 执行数据库迁移

```bash
python manage.py makemigrations
python manage.py migrate
```

### 7. 创建超级管理员（用于后台管理及删除商品）

```bash
python manage.py createsuperuser
```

### 8. 启动 Web 服务

```bash
python manage.py runserver
```

访问：http://127.0.0.1:8000

---

## 使用说明

### 用户角色与功能

| 角色 | 功能说明 |
|------|----------|
| 普通用户 | 查看商品、搜索、价格趋势、关注/取消关注、个人中心、接收降价邮件 |
| 管理员 | 普通用户所有权限 + 删除商品（商品列表页可见红色删除按钮） |

### 测试账号

| 用户名 | 密码 | 角色 |
|--------|------|------|
| testuser | test123456 | 普通用户 |
| admin | admin123 | 管理员 |

> 注：测试账号需在数据库中预先创建，或通过注册页面自行注册。

### 核心操作流程

1. **浏览商品**：顶部导航栏按品类、平台筛选
2. **查看价格趋势**：点击商品列表中的"价格趋势"按钮，可查看折线图 + 点击"价格趋势分析"获取虚假折扣报告
3. **关注商品**：在商品列表或价格趋势页点击"关注"，关注商品会在个人中心显示
4. **接收降价预警**：系统每日自动检测真实降价商品，发送邮件到用户注册邮箱
5. **管理员删除商品**：在商品列表页点击"删除"按钮，确认后级联删除所有数据

### 定时任务配置（Windows）

1. 创建批处理脚本 `run_check_price.bat`：

```batch
@echo off
cd /d "D:\price-monitor"
C:\Users\你的用户名\miniconda3\envs\price_monitor\python.exe manage.py check_price_drops
```

2. 打开"任务计划程序" → 创建基本任务：
   - 名称：`PriceMonitorDailyCheck`
   - 触发器：每天 08:00
   - 操作：启动上述 `.bat` 文件


## 常见问题

### 1. 爬虫采集失败怎么办？
- 检查网络是否稳定
- 检查浏览器驱动（DrissionPage 自动管理）
- 查看日志文件 `logs/`

### 2. 收不到降价预警邮件？
- 确认 `settings.py` 中已配置真实邮箱（建议使用 163/QQ 邮箱 + 授权码）
- 检查任务计划程序是否正常执行

### 3. 如何新增品类或平台？
- 修改 `models.py` 中的 `CATEGORIES` 和 `PLATFORMS` 列表
- 重新运行迁移命令

### 4. Django 迁移报错？
- 确保 MySQL 服务已启动
- 检查数据库用户名密码是否正确

---

## 作者与致谢

- **作者**：万娜
- **指导教师**：张娟
- **毕业院校**：景德镇陶瓷大学 信息工程学院 人工智能专业（2022级）
- **毕业年份**：2026年

感谢所有在系统设计与论文撰写过程中提供帮助的老师与同学。

---

## 许可证

本项目仅供学习与毕业设计展示使用，未经授权不得用于商业用途。