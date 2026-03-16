#!/usr/bin/env python3
"""清空知識庫中已匯入的所有文件典籍。

操作範圍：
  1. 刪除 Milvus collection（向量索引全清）
  2. 清空 PostgreSQL documents 表（文件 metadata）
  3. 可選：同時清空 chat_messages / chat_sessions

Usage:
    # 互動確認模式（預設）
    python scripts/reset_knowledge_base.py

    # 靜默模式（CI/自動化用）
    python scripts/reset_knowledge_base.py --yes

    # 只清向量，保留 PostgreSQL 記錄
    python scripts/reset_knowledge_base.py --vectors-only

    # 只清 PostgreSQL，保留向量（不建議，會造成不一致）
    python scripts/reset_knowledge_base.py --db-only

    # 同時清空對話紀錄
    python scripts/reset_knowledge_base.py --include-chat-history
"""
from __future__ import annotations

import argparse
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from dotenv import load_dotenv
load_dotenv()


# ── Milvus reset ───────────────────────────────────────────────────────

def reset_milvus(host: str, port: int, collection_name: str) -> None:
    from pymilvus import connections, utility

    connections.connect("default", host=host, port=port)

    if utility.has_collection(collection_name):
        utility.drop_collection(collection_name)
        print(f"  ✓ Milvus collection 已刪除：{collection_name}")
    else:
        print(f"  ℹ  Milvus collection 不存在（已是空的）：{collection_name}")


# ── PostgreSQL reset ───────────────────────────────────────────────────

async def reset_postgres(database_url: str, include_chat: bool) -> None:
    import sqlalchemy as sa
    from sqlalchemy.ext.asyncio import create_async_engine

    engine = create_async_engine(database_url)
    async with engine.begin() as conn:
        result = await conn.execute(sa.text("DELETE FROM documents"))
        print(f"  ✓ documents 表已清空（刪除 {result.rowcount} 筆）")

        if include_chat:
            await conn.execute(sa.text("DELETE FROM chat_messages"))
            await conn.execute(sa.text("DELETE FROM chat_sessions"))
            print("  ✓ chat_messages / chat_sessions 已清空")

    await engine.dispose()


# ── Main ───────────────────────────────────────────────────────────────

def confirm(prompt: str) -> bool:
    ans = input(f"{prompt} [y/N] ").strip().lower()
    return ans == "y"


def main() -> None:
    parser = argparse.ArgumentParser(description="清空一貫道知識庫")
    parser.add_argument("--yes", "-y", action="store_true", help="跳過確認，直接執行")
    parser.add_argument("--vectors-only", action="store_true", help="只清 Milvus 向量")
    parser.add_argument("--db-only", action="store_true", help="只清 PostgreSQL documents 表")
    parser.add_argument("--include-chat-history", action="store_true", help="同時清空對話紀錄")
    parser.add_argument("--milvus-host", default=os.getenv("MILVUS_HOST", "localhost"))
    parser.add_argument("--milvus-port", type=int, default=int(os.getenv("MILVUS_PORT", "19530")))
    parser.add_argument(
        "--collection",
        default=os.getenv("MILVUS_COLLECTION", "yiguandao_kb"),
    )
    args = parser.parse_args()

    database_url = os.getenv(
        "DATABASE_URL",
        "postgresql+asyncpg://yiguandao:secret@localhost:5436/yiguandao_kb",
    )

    # ── 顯示操作摘要 ──
    print("\n⚠️  即將執行以下清空操作：")
    if not args.db_only:
        print(f"  • Milvus collection '{args.collection}' @ {args.milvus_host}:{args.milvus_port}")
    if not args.vectors_only:
        print(f"  • PostgreSQL documents 表 @ {database_url.split('@')[-1]}")
        if args.include_chat_history:
            print("  • PostgreSQL chat_messages / chat_sessions 表")
    print()

    if not args.yes:
        if not confirm("確定要清空知識庫嗎？此操作無法復原。"):
            print("已取消。")
            sys.exit(0)

    # ── 執行清空 ──
    if not args.db_only:
        print("\n[1/2] 清空 Milvus 向量...")
        try:
            reset_milvus(args.milvus_host, args.milvus_port, args.collection)
        except Exception as e:
            print(f"  ✗ Milvus 清空失敗：{e}")

    if not args.vectors_only:
        print("\n[2/2] 清空 PostgreSQL...")
        try:
            asyncio.run(reset_postgres(database_url, args.include_chat_history))
        except Exception as e:
            print(f"  ✗ PostgreSQL 清空失敗：{e}")

    print("\n✅ 知識庫已清空。重新匯入文件：")
    print("   python scripts/ingest_documents.py --path data/raw/\n")


if __name__ == "__main__":
    main()
