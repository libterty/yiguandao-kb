#!/usr/bin/env python3
"""CLI 工具：從典籍文件自動生成 QA 訓練資料集。

此腳本讀取 PDF/DOCX 文件，切割為切塊後，
對每個切塊呼叫 LLM 生成問答對，輸出為 JSON 格式。

生成的 QA 資料集用途：
  1. Fine-tuning：微調 LLM，提升一貫道問答的準確度與語氣
  2. Evaluation：評測 RAG 系統的召回率（Ground Truth 比對）

Usage:
    # 基本用法
    python scripts/generate_qa_dataset.py --file data/raw/经典.pdf --output data/processed/qa_dataset.json

    # 自訂每個切塊生成的 QA 對數（預設 3 對）
    python scripts/generate_qa_dataset.py --file data/raw/经典.pdf --pairs-per-chunk 5
"""
import argparse
import os
import sys
from pathlib import Path

# 將專案根目錄加入 Python 路徑
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from dotenv import load_dotenv
load_dotenv()  # 載入 LLM_PROVIDER、LLM_MODEL 等環境變數

from src.ingestion.chunker import SmartChunker
from src.ingestion.pdf_parser import DocumentParser
from src.finetuning.qa_generator import QADatasetGenerator


def main():
    parser = argparse.ArgumentParser(description="QA 資料集生成工具")
    parser.add_argument("--file", required=True, help="來源 PDF/DOCX 文件路徑")
    parser.add_argument(
        "--output",
        default="data/processed/qa_dataset.json",
        help="輸出 JSON 檔案路徑（預設: data/processed/qa_dataset.json）",
    )
    parser.add_argument(
        "--pairs-per-chunk",
        type=int,
        default=3,
        help="每個切塊生成的 QA 對數量（預設: 3）",
    )
    args = parser.parse_args()

    # Step 1：解析文件，取得純文字內容
    doc_parser = DocumentParser()
    # Step 2：切塊（max_tokens=512，與 RAG 系統匯入時相同設定）
    chunker = SmartChunker(max_tokens=512)
    # Step 3：初始化 QA 生成器（使用 LLM 生成 QA 對）
    qa_gen = QADatasetGenerator()

    doc = doc_parser.parse(args.file)
    chunks = chunker.chunk(doc)
    print(f"Parsed {len(chunks)} chunks from {args.file}")

    # Step 4：對每個切塊生成 QA 對，儲存至 JSON 檔案
    pairs = qa_gen.generate_from_chunks(
        chunks,
        num_pairs_per_chunk=args.pairs_per_chunk,
        output_path=Path(args.output),
    )
    print(f"Generated {len(pairs)} QA pairs → {args.output}")


if __name__ == "__main__":
    main()
