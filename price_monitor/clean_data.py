import os
import sys
import pandas as pd

# 配置
INPUT_DIR = 'data'            # 原始数据文件夹
OUTPUT_DIR = 'data_cleaned'   # 清洗后输出文件夹
URL_COL = 'url'               # URL列名
DATE_COL = '日期'             # 日期列名（用于daily表）
AD_KEYWORDS = ['simba.taobao.com', 'click.simba.taobao.com']  # 淘宝广告链接关键词

def process_file(file_path, platform, file_type):
    """
    处理单个文件，返回清洗后的DataFrame
    file_type: 'initial' 或 'daily'
    """
    # 尝试多种编码读取
    encodings = ['utf-8-sig', 'gbk', 'gb2312']
    for enc in encodings:
        try:
            df = pd.read_csv(file_path, encoding=enc)
            print(f"  读取成功，编码：{enc}")
            break
        except UnicodeDecodeError:
            continue
    else:
        print(f"  无法读取 {file_path}，跳过")
        return None

    if URL_COL not in df.columns:
        print(f"  文件缺少 '{URL_COL}' 列，跳过")
        return None

    # ========== 1. 去除淘宝广告链接（所有文件） ==========
    if platform == 'taobao':
        before = len(df)
        # 检查url列是否包含广告关键词
        mask = df[URL_COL].astype(str).apply(
            lambda x: any(kw in x for kw in AD_KEYWORDS)
        )
        df = df[~mask]
        print(f"  移除淘宝广告链接：{before - len(df)} 条")

    # ========== 2. 根据文件类型去重 ==========
    if file_type == 'initial':
        # 初始表：先按URL去重
        before = len(df)
        df.drop_duplicates(subset=[URL_COL], keep='first', inplace=True)
        print(f"  第一次去重（URL）：{before - len(df)}条重复项，{before}条数据 -> {len(df)}条数据")

        # 再按item_id/sku去重
        sku_col = 'item_id/sku'
        if sku_col not in df.columns:
            print(f"  警告：文件缺少 '{sku_col}' 列，跳过第二次去重")
        else:
            before = len(df)
            df.drop_duplicates(subset=[sku_col], keep='first', inplace=True)
            print(f"  第二次去重（{sku_col}）：{before - len(df)}条重复项，{before} -> {len(df)}")

    elif file_type == 'daily':
        # 日常表：按(url, 日期)联合去重
        if DATE_COL not in df.columns:
            print(f"  警告：daily文件缺少 '{DATE_COL}' 列，无法按日期去重")
        else:
            before = len(df)
            df.drop_duplicates(subset=[URL_COL, DATE_COL], keep='first', inplace=True)
            print(f"  联合去重（URL+日期）：{before - len(df)}条重复项，{before} -> {len(df)}")

    else:
        print(f"  未知文件类型，跳过去重")

    return df

def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # 获取命令行参数（多个文件名）
    args = sys.argv[1:]
    if args:
        # 有参数：只处理指定的文件
        filenames = args
        print(f"===== 清洗指定文件（共 {len(filenames)} 个）=====")
        for fn in filenames:
            print(f"  - {fn}")
    else:
        # 无参数：处理所有CSV文件
        filenames = [f for f in os.listdir(INPUT_DIR) if f.lower().endswith('.csv')]
        print(f"===== 清洗全部文件（共 {len(filenames)} 个）=====")

    for filename in filenames:
        file_path = os.path.join(INPUT_DIR, filename)
        if not os.path.exists(file_path):
            print(f"文件 {file_path} 不存在，跳过")
            continue

        print(f"\n处理文件：{filename}")

        # 识别平台
        if '_jd_' in filename:
            platform = 'jd'
        elif '_tb_' in filename:
            platform = 'taobao'
        else:
            print(f"  无法从文件名识别平台，跳过")
            continue

        # 识别文件类型
        if '_initial' in filename:
            file_type = 'initial'
        elif '_daily' in filename:
            file_type = 'daily'
        else:
            print(f"  无法从文件名识别类型（initial/daily），跳过")
            continue

        df_clean = process_file(file_path, platform, file_type)
        if df_clean is None:
            continue

        output_path = os.path.join(OUTPUT_DIR, filename)
        df_clean.to_csv(output_path, index=False, encoding='utf-8-sig')
        print(f"  已保存：{output_path}")

    print("\n清洗完成！")

if __name__ == '__main__':
    main()