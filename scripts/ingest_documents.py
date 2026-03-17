#!/usr/bin/env python3
"""CLI 工具：將文件匯入一貫道知識庫。

此腳本是文件匯入的命令列入口，會依序執行：
  解析文件 → 切塊 → 向量化 → 寫入 Milvus

Usage:
    # 匯入整個目錄（批次處理）
    python scripts/ingest_documents.py --path data/raw/

    # 匯入單一文件
    python scripts/ingest_documents.py --file data/raw/经典.pdf

    # 指定自訂 Milvus 位址
    python scripts/ingest_documents.py --path data/raw/ --milvus-host 192.168.1.100 --milvus-port 19530
"""
import argparse
import os
import sys

# 將專案根目錄加入 Python 路徑，讓 scripts/ 目錄下能 import src/
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from dotenv import load_dotenv
load_dotenv()  # 載入 .env 檔案（MILVUS_HOST、EMBEDDING_PROVIDER 等）

from loguru import logger
from src.ingestion.pipeline import IngestionPipeline


def main():
    parser = argparse.ArgumentParser(description="一貫道知識庫 — 文件匯入工具")
    # --path 與 --file 互斥，至少提供一個
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--path", help="批次匯入目錄（匯入目錄下所有 PDF/DOCX）")
    group.add_argument("--file", help="匯入單一文件")
    parser.add_argument("--milvus-host", default="localhost", help="Milvus 主機位址")
    parser.add_argument("--milvus-port", type=int, default=19530, help="Milvus 連接埠")
    args = parser.parse_args()

    # 初始化匯入管線（會連線 Milvus 並建立 Collection）
    pipeline = IngestionPipeline(
        milvus_host=args.milvus_host,
        milvus_port=args.milvus_port,
    )

    if args.file:
        # 單一文件匯入
        result = pipeline.ingest_file(args.file)
        logger.success(f"Ingested: {result}")
    else:
        # 目錄批次匯入，逐一處理每個文件
        results = pipeline.ingest_directory(args.path)
        logger.success(f"Ingested {len(results)} documents")
        for r in results:
            # 顯示每個文件的匯入結果（檔名 + 切塊數）
            print(f"  ✓ {r['filename']} — {r['chunks']} chunks")


if __name__ == "__main__":
    main()
