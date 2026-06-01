@echo off
chcp 65001 > nul
cd /d "F:\毕业设计2.0\web"
C:\Users\86157\miniconda3\python.exe manage.py check_price_drops
pause