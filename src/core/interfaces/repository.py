"""Repository 介面（Repository Pattern + DIP）。

高階服務只依賴這些介面，不依賴 SQLAlchemy 具體實作。
可在測試時替換為 InMemory 實作，無需真實資料庫。
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Sequence, TYPE_CHECKING

if TYPE_CHECKING:
    from src.core.domain.chunk import Chunk


class IUserRepository(ABC):
    """使用者資料存取介面。"""

    @abstractmethod
    async def find_by_username(self, username: str) -> Any | None:
        """依使用者名稱查詢，找不到回傳 None。"""

    @abstractmethod
    async def create(
        self,
        username: str,
        hashed_password: str,
        role: str,
    ) -> Any:
        """建立新使用者並回傳 ORM 實例。"""


class IDocumentRepository(ABC):
    """文件 metadata 資料存取介面。"""

    @abstractmethod
    async def create(
        self,
        filename: str,
        doc_hash: str,
        pages: int,
        chunk_count: int,
        uploaded_by: int,
    ) -> Any:
        """新增文件紀錄。"""

    @abstractmethod
    async def list_all(self) -> Sequence[Any]:
        """取得所有文件（依上傳時間倒序）。"""

    @abstractmethod
    async def find_by_hash(self, doc_hash: str) -> Any | None:
        """依 SHA-256 指紋查詢，避免重複匯入。"""

    @abstractmethod
    async def delete(self, document_id: int) -> bool:
        """刪除指定文件紀錄，成功回傳 True。"""


class IVectorRepository(ABC):
    """向量資料庫寫入介面（Milvus）。

    與 IVectorRetriever（讀取）分開，符合 ISP。
    """

    @abstractmethod
    def store_chunks(
        self,
        chunks: list["Chunk"],
        embeddings: list[list[float]],
    ) -> int:
        """批次儲存切塊向量，回傳成功寫入數量。"""

    @abstractmethod
    def delete_by_doc_hash(self, doc_hash: str) -> int:
        """刪除指定文件的所有向量，回傳刪除數量。"""
