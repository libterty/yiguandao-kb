#!/usr/bin/env python3
"""CLI script to ingest documents into the knowledge base.

Usage:
    python scripts/ingest_documents.py --path data/raw/
    python scripts/ingest_documents.py --file data/raw/经典.pdf
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from dotenv import load_dotenv
load_dotenv()

from loguru import logger
from src.ingestion.pipeline import IngestionPipeline


def main():
    parser = argparse.ArgumentParser(description="一貫道知識庫 — 文件匯入工具")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--path", help="批次匯入目錄")
    group.add_argument("--file", help="匯入單一文件")
    parser.add_argument("--milvus-host", default="localhost")
    parser.add_argument("--milvus-port", type=int, default=19530)
    args = parser.parse_args()

    pipeline = IngestionPipeline(
        milvus_host=args.milvus_host,
        milvus_port=args.milvus_port,
    )

    if args.file:
        result = pipeline.ingest_file(args.file)
        logger.success(f"Ingested: {result}")
    else:
        results = pipeline.ingest_directory(args.path)
        logger.success(f"Ingested {len(results)} documents")
        for r in results:
            print(f"  ✓ {r['filename']} — {r['chunks']} chunks")


if __name__ == "__main__":
    main()
