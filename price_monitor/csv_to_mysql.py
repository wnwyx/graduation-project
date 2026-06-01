import os
import sys
import pandas as pd
import pymysql
import re

# ==================== 配置 ====================
DATA_DIR = 'data_cleaned'  # 清洗后 CSV 文件目录
DB_CONFIG = {
    'host': 'localhost',
    'port': 3306,
    'user': 'root',
    'password': 'wn20031008',
    'database': 'price_db',
    'charset': 'utf8mb4'
}
# =============================================

def get_connection():
    conn = pymysql.connect(
        host=DB_CONFIG['host'],
        port=DB_CONFIG['port'],
        user=DB_CONFIG['user'],
        password=DB_CONFIG['password'],
        database=DB_CONFIG['database'],
        charset=DB_CONFIG['charset']
    )
    return conn

def get_safe_table_name(filename):
    base = os.path.splitext(filename)[0]
    safe = re.sub(r'[^\u4e00-\u9fa5a-zA-Z0-9_]', '_', base)
    if safe and safe[0].isdigit():
        safe = 't_' + safe
    return safe

def infer_mysql_type(col_name, series):
    if col_name == 'item_id/sku':
        return 'VARCHAR(100)'
    if col_name == 'url':
        return 'VARCHAR(2000)'
    if pd.api.types.is_integer_dtype(series):
        return 'INT'
    elif pd.api.types.is_float_dtype(series):
        return 'DECIMAL(10,2)'
    elif pd.api.types.is_datetime64_any_dtype(series):
        return 'DATE'
    else:
        max_len = series.astype(str).str.len().max()
        if pd.isna(max_len) or max_len == 0:
            return 'VARCHAR(255)'
        length = min(int(max_len), 500)
        return f'VARCHAR({length})'

def create_initial_table(conn, table_name, df):
    """创建初始表，主键为 item_id/sku，同时保留自增 id 作为辅助排序"""
    columns = []
    # 主键列
    columns.append("`item_id/sku` VARCHAR(100) NOT NULL PRIMARY KEY")
    # 自增 id（用于排序，非主键）
    columns.append("`id` INT NOT NULL AUTO_INCREMENT UNIQUE KEY")
    for col in df.columns:
        if col == 'item_id/sku':
            continue
        mysql_type = infer_mysql_type(col, df[col])
        col_escaped = f"`{col}`"
        columns.append(f"{col_escaped} {mysql_type}")
    create_sql = f"CREATE TABLE IF NOT EXISTS `{table_name}` (\n  " + ",\n  ".join(columns) + "\n) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;"
    with conn.cursor() as cursor:
        cursor.execute(create_sql)
    conn.commit()
    print(f"表 {table_name} 创建成功")

def create_daily_table(conn, table_name, df, ref_table):
    """创建日常表，使用 item_id/sku 作为外键，添加唯一索引 (item_id/sku, 日期)"""
    columns = []
    columns.append("`id` INT NOT NULL AUTO_INCREMENT PRIMARY KEY")
    for col in df.columns:
        mysql_type = infer_mysql_type(col, df[col])
        col_escaped = f"`{col}`"
        columns.append(f"{col_escaped} {mysql_type}")
    if 'item_id/sku' not in df.columns or '日期' not in df.columns:
        raise ValueError(f"日常表 {table_name} 缺少 'item_id/sku' 或 '日期' 列")
    # 联合唯一索引
    columns.append("UNIQUE KEY `item_date` (`item_id/sku`, `日期`)")
    # 外键引用初始表的 item_id/sku
    columns.append(f"FOREIGN KEY (`item_id/sku`) REFERENCES `{ref_table}` (`item_id/sku`) ON DELETE CASCADE")
    create_sql = f"CREATE TABLE IF NOT EXISTS `{table_name}` (\n  " + ",\n  ".join(columns) + "\n) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;"
    with conn.cursor() as cursor:
        cursor.execute(create_sql)
    conn.commit()
    print(f"表 {table_name} 创建成功")

def import_csv_to_table(conn, table_name, df, replace=False):
    if replace:
        with conn.cursor() as cursor:
            cursor.execute(f"DELETE FROM `{table_name}`")
            cursor.execute(f"ALTER TABLE `{table_name}` AUTO_INCREMENT = 1")
        conn.commit()
        print(f"  清空表 {table_name} 并重置自增计数器")

    cols = ','.join([f"`{col}`" for col in df.columns])
    placeholders = ','.join(['%s'] * len(df.columns))
    if replace:
        insert_sql = f"INSERT INTO `{table_name}` ({cols}) VALUES ({placeholders})"
    else:
        insert_sql = f"INSERT IGNORE INTO `{table_name}` ({cols}) VALUES ({placeholders})"

    with conn.cursor() as cursor:
        for _, row in df.iterrows():
            values = [None if pd.isna(v) else v for v in row]
            cursor.execute(insert_sql, values)
    conn.commit()

def main():
    args = sys.argv[1:]
    full_mode = (len(args) == 0)

    if full_mode:
        print("===== 全量覆盖模式：将处理所有表并完全替换数据 =====")
    else:
        print(f"===== 指定表覆盖模式：将仅处理以下表 =====")
        for t in args:
            print(f"  - {t}")

    files_by_category = {}
    for filename in os.listdir(DATA_DIR):
        if not filename.lower().endswith('.csv'):
            continue
        filepath = os.path.join(DATA_DIR, filename)
        parts = filename.split('_')
        if len(parts) < 3:
            print(f"跳过不符合命名规则的文件: {filename}")
            continue
        category = parts[0]
        platform = parts[1]
        file_type = '_'.join(parts[2:]).replace('.csv', '')
        key = (category, platform)
        if key not in files_by_category:
            files_by_category[key] = {'initial': None, 'daily': None}
        if file_type == 'initial':
            files_by_category[key]['initial'] = filepath
        elif file_type == 'daily':
            files_by_category[key]['daily'] = filepath

    for (category, platform), files in files_by_category.items():
        initial_file = files['initial']
        daily_file = files['daily']

        if not initial_file:
            print(f"品类 {category} {platform} 缺少初始文件，跳过")
            continue

        initial_table = get_safe_table_name(f"{category}_{platform}_initial")
        should_process_initial = full_mode or (initial_table in args)

        if should_process_initial:
            print(f"\n处理初始表: {initial_table}")
            try:
                df_initial = pd.read_csv(initial_file, encoding='utf-8-sig')
            except UnicodeDecodeError:
                df_initial = pd.read_csv(initial_file, encoding='gbk')

            if 'item_id/sku' not in df_initial.columns:
                print(f"  警告：初始文件 {initial_file} 缺少 item_id/sku 列，跳过")
                continue

            conn = get_connection()
            try:
                create_initial_table(conn, initial_table, df_initial)
                import_csv_to_table(conn, initial_table, df_initial, replace=True)
                print(f"  初始表 {initial_table} 数据导入完成，共 {len(df_initial)} 行")
            except Exception as e:
                print(f"  处理初始表 {initial_table} 失败: {e}")
            finally:
                conn.close()
        else:
            print(f"跳过 {initial_table}（未在参数列表中）")

        if daily_file:
            daily_table = get_safe_table_name(f"{category}_{platform}_daily")
            should_process_daily = full_mode or (daily_table in args)

            if should_process_daily:
                print(f"\n处理日常表: {daily_table}")
                try:
                    df_daily = pd.read_csv(daily_file, encoding='utf-8-sig')
                except UnicodeDecodeError:
                    df_daily = pd.read_csv(daily_file, encoding='gbk')

                if 'item_id/sku' not in df_daily.columns:
                    print(f"  警告：日常文件 {daily_file} 缺少 item_id/sku 列，跳过")
                    continue

                conn = get_connection()
                try:
                    create_daily_table(conn, daily_table, df_daily, initial_table)
                    import_csv_to_table(conn, daily_table, df_daily, replace=True)
                    print(f"  日常表 {daily_table} 数据导入完成，共 {len(df_daily)} 行")
                except Exception as e:
                    print(f"  处理日常表 {daily_table} 失败: {e}")
                finally:
                    conn.close()
            else:
                print(f"跳过 {daily_table}（未在参数列表中）")
        else:
            print(f"品类 {category} {platform} 没有日常文件")

if __name__ == '__main__':
    main()