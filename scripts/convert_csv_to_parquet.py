import os
import time
import duckdb

def convert_csv_to_parquet(csv_path: str, parquet_path: str):
    print(f"开始转换 CSV 文件: {csv_path}")
    start_time = time.time()
    
    csv_size_mb = os.path.getsize(csv_path) / (1024 * 1024)
    print(f"原始 CSV 文件大小: {csv_size_mb:.2f} MB")
    
    con = duckdb.connect()
    
    # 统计 CSV 总行数
    print("正在使用 DuckDB 读取并转换...")
    query = f"""
    COPY (
        SELECT * 
        FROM read_csv_auto('{csv_path.replace("\\", "/")}', header=True)
    ) TO '{parquet_path.replace("\\", "/")}' (FORMAT PARQUET, COMPRESSION ZSTD);
    """
    con.execute(query)
    
    elapsed = time.time() - start_time
    parquet_size_mb = os.path.getsize(parquet_path) / (1024 * 1024)
    
    print(f"转换完成！用时: {elapsed:.2f} 秒")
    print(f"生成 Parquet 文件大小: {parquet_size_mb:.2f} MB (压缩率: {(1 - parquet_size_mb/csv_size_mb)*100:.2f}%)")
    
    # 校验转换后的文件
    print("\n--- Parquet 数据校验 ---")
    parquet_count = con.execute(f"SELECT COUNT(*) FROM '{parquet_path.replace('\\', '/')}'").fetchone()[0]
    print(f"Parquet 总行数: {parquet_count:,}")
    
    print("\n字段 Schema:")
    schema = con.execute(f"DESCRIBE SELECT * FROM '{parquet_path.replace('\\', '/')}'").fetchall()
    for col, dtype, *_ in schema:
        print(f" - {col}: {dtype}")
        
    print("\n数据前 3 行预览:")
    sample = con.execute(f"SELECT id, UserName, Talker, Time, Type, Content FROM '{parquet_path.replace('\\', '/')}' LIMIT 3").fetchall()
    for row in sample:
        print(row)

if __name__ == "__main__":
    csv_file = r"C:\Users\imgwho\Desktop\projects\20251215-chat-analysis\e_vdata_message_202511.csv"
    parquet_file = r"C:\Users\imgwho\Desktop\projects\20251215-chat-analysis\e_vdata_message_202511.parquet"
    convert_csv_to_parquet(csv_file, parquet_file)
