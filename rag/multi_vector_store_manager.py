# rag/multi_vector_store_manager.py
import os
from typing import List, Dict, Any, Optional
from langchain_classic.schema import Document as LangchainDocument
from .vector_store import VectorStore


class MultiVectorStoreManager:
    """多向量存储管理器，支持多个独立的向量存储库"""

    def __init__(self, base_path: str = "./rag/vector_stores"):
        """初始化多向量存储管理器
        
        Args:
            base_path: 向量存储库的基础路径
        """
        self.base_path = base_path
        self.vector_stores: Dict[str, VectorStore] = {}
        self._ensure_base_path_exists()

    def _ensure_base_path_exists(self):
        """确保基础路径存在"""
        os.makedirs(self.base_path, exist_ok=True)

    def get_vector_store(self, store_name: str) -> VectorStore:
        """获取指定名称的向量存储
        
        Args:
            store_name: 向量存储库名称
        
        Returns:
            VectorStore实例
        """
        if store_name not in self.vector_stores:
            # 为每个存储库创建独立的路径
            store_path = os.path.join(self.base_path, store_name)
            self.vector_stores[store_name] = VectorStore(vector_store_path=store_path)
        return self.vector_stores[store_name]

    def add_documents_to_store(self, store_name: str, documents: List[LangchainDocument]) -> bool:
        """向指定存储库添加文档
        
        Args:
            store_name: 向量存储库名称
            documents: 文档列表
        
        Returns:
            是否添加成功
        """
        vector_store = self.get_vector_store(store_name)
        return vector_store.add_documents(documents)

    def search_store(self, store_name: str, query: str, k: int = 5,
                    filter_metadata: Dict[str, Any] = None) -> List[LangchainDocument]:
        """在指定存储库中搜索相关文档
        
        Args:
            store_name: 向量存储库名称
            query: 查询字符串
            k: 返回结果数量
            filter_metadata: 元数据过滤条件
        
        Returns:
            相关文档列表
        """
        if store_name not in self.vector_stores:
            # 如果存储库不存在，尝试加载
            try:
                self.get_vector_store(store_name)
            except Exception:
                return []
        
        vector_store = self.vector_stores[store_name]
        return vector_store.search(query, k, filter_metadata)

    def list_stores(self) -> List[str]:
        """列出所有可用的向量存储库
        
        Returns:
            存储库名称列表
        """
        # 检查内存中已加载的存储库
        loaded_stores = list(self.vector_stores.keys())
        
        # 检查磁盘上存在但未加载的存储库
        if os.path.exists(self.base_path):
            for item in os.listdir(self.base_path):
                item_path = os.path.join(self.base_path, item)
                # 检查是否存在index.faiss文件
                if os.path.isdir(item_path) and os.path.exists(os.path.join(item_path, "index.faiss")):
                    if item not in loaded_stores:
                        loaded_stores.append(item)
        
        return loaded_stores

    def get_store_document_count(self, store_name: str) -> int:
        """获取指定存储库中的文档数量
        
        Args:
            store_name: 向量存储库名称
        
        Returns:
            文档数量
        """
        if store_name not in self.vector_stores:
            try:
                self.get_vector_store(store_name)
            except Exception:
                return 0
        
        vector_store = self.vector_stores[store_name]
        return vector_store.get_document_count()

    def clear_store(self, store_name: str) -> bool:
        """清空指定的向量存储库
        
        Args:
            store_name: 向量存储库名称
        
        Returns:
            是否清空成功
        """
        if store_name in self.vector_stores:
            try:
                # 清空向量存储
                self.vector_stores[store_name].clear()
                # 从内存中移除
                del self.vector_stores[store_name]
                return True
            except Exception:
                return False
        return False

    def search_across_stores(self, query: str, k: int = 5, 
                           store_names: Optional[List[str]] = None,
                           weights: Optional[Dict[str, float]] = None) -> List[LangchainDocument]:
        """跨多个存储库搜索
        
        Args:
            query: 查询字符串
            k: 每个存储库返回的结果数量
            store_names: 要搜索的存储库名称列表，None表示搜索所有
            weights: 每个存储库的权重字典
        
        Returns:
            合并后的相关文档列表
        """
        if store_names is None:
            store_names = self.list_stores()
        
        all_results = []
        
        for store_name in store_names:
            results = self.search_store(store_name, query, k=k)
            # 为结果添加存储库信息
            for doc in results:
                doc.metadata['store_name'] = store_name
                # 如果有权重，应用权重
                if weights and store_name in weights:
                    doc.metadata['weight'] = weights[store_name]
                all_results.append(doc)
        
        # 简单排序：按存储库权重排序
        if weights:
            all_results.sort(key=lambda x: x.metadata.get('weight', 1.0), reverse=True)
        
        return all_results[:k]  # 返回前k个结果