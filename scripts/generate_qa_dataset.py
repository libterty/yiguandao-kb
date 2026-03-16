#!/usr/bin/env python3
"""Generate QA dataset from ingested document chunks.

Usage:
    python scripts/generate_qa_dataset.py --file data/raw/经典.pdf --output data/processed/qa_dataset.json
"""
import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from dotenv import load_dotenv
load_dotenv()

from src.ingestion.chunker import SmartChunker
from src.ingestion.pdf_parser import DocumentParser
from src.finetuning.qa_generator import QADatasetGenerator


def main():
    parser = argparse.ArgumentParser(description="QA 資料集生成工具")
    parser.add_argument("--file", required=True, help="來源 PDF 文件")
    parser.add_argument("--output", default="data/processed/qa_dataset.json")
    parser.add_argument("--pairs-per-chunk", type=int, default=3)
    args = parser.parse_args()

    doc_parser = DocumentParser()
    chunker = SmartChunker(max_tokens=512)
    qa_gen = QADatasetGenerator()

    doc = doc_parser.parse(args.file)
    chunks = chunker.chunk(doc)
    print(f"Parsed {len(chunks)} chunks from {args.file}")

    pairs = qa_gen.generate_from_chunks(
        chunks,
        num_pairs_per_chunk=args.pairs_per_chunk,
        output_path=Path(args.output),
    )
    print(f"Generated {len(pairs)} QA pairs → {args.output}")


if __name__ == "__main__":
    main()
