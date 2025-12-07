# rag/rag_manager.py
import os
from typing import List, Dict, Any, Optional
from langchain_classic.schema import Document as LangchainDocument
from .document_processor import DocumentProcessor
from .vector_store import VectorStore
from .indexer import CodeBaseIndexer
from .multi_vector_store_manager import MultiVectorStoreManager


class RAGManager:
    """RAG管理器，整合文档处理、向量存储和检索功能"""

    def __init__(self, vector_store_path: str = "./rag/vector_store"):
        self.document_processor = DocumentProcessor()
        self.multi_store_manager = MultiVectorStoreManager(base_path="./rag/vector_stores")
        
        # 兼容原有功能，默认使用 'default' 存储库
        self.vector_store = self.multi_store_manager.get_vector_store('default')
        
        self.code_indexer = CodeBaseIndexer(
            vector_store=self.vector_store,
            document_processor=self.document_processor
        )

        # 初始化时索引项目自身代码（可选）
        self.project_root = os.path.abspath(os.path.join(
            os.path.dirname(__file__), ".."
        ))

    def index_project_code(self, store_name: str = 'code') -> Dict[str, Any]:
        """索引项目自身代码作为RAG数据源

        Args:
            store_name: 存储库名称，默认为'code'

        Returns:
            索引统计信息
        """
        # 为代码创建专门的向量存储
        code_vector_store = self.multi_store_manager.get_vector_store(store_name)
        code_indexer = CodeBaseIndexer(
            vector_store=code_vector_store,
            document_processor=self.document_processor
        )
        
        result = code_indexer.index_project(self.project_root)
        result['store_name'] = store_name
        return result

    def add_document(self, file_path: str, store_name: str = 'documents') -> Dict[str, Any]:
        """添加单个文档到RAG系统

        Args:
            file_path: 文件路径
            store_name: 存储库名称，默认为'documents'

        Returns:
            添加结果信息
        """
        try:
            documents = self.document_processor.process_file(file_path)
            # 为文档添加来源信息
            for doc in documents:
                doc.metadata['source_type'] = 'document'
                doc.metadata['file_path'] = file_path
            
            success = self.multi_store_manager.add_documents_to_store(store_name, documents)

            return {
                "success": success,
                "file_path": file_path,
                "document_chunks": len(documents),
                "store_name": store_name
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }

    def add_web_content(self, url: str, content: str, title: str = None, store_name: str = 'web_content') -> Dict[str, Any]:
        """添加网页内容到RAG系统

        Args:
            url: 网页URL
            content: 网页内容
            title: 网页标题
            store_name: 存储库名称，默认为'web_content'

        Returns:
            添加结果信息
        """
        try:
            documents = self.document_processor.process_web_content(url, content, title)
            # 为文档添加来源信息
            for doc in documents:
                doc.metadata['type'] = 'web_content'
                doc.metadata['url'] = url
            
            success = self.multi_store_manager.add_documents_to_store(store_name, documents)

            return {
                "success": success,
                "url": url,
                "document_chunks": len(documents),
                "store_name": store_name
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }

    def retrieve(self, query: str, k: int = 5,
                 source_type: str = None, store_name: str = None) -> List[LangchainDocument]:
        """检索相关文档

        Args:
            query: 查询字符串
            k: 返回结果数量
            source_type: 源类型过滤，可选值：'code', 'web_content', 'document'
            store_name: 指定存储库名称，None表示搜索所有或根据source_type选择

        Returns:
            相关文档列表
        """
        # 如果指定了存储库，直接搜索
        if store_name:
            return self.multi_store_manager.search_store(store_name, query, k=k)
        
        # 根据source_type选择存储库
        store_names = None
        weights = None
        
        if source_type == 'code':
            store_names = ['code']
        elif source_type == 'web_content':
            store_names = ['web_content']
        elif source_type == 'document':
            store_names = ['documents']
        else:
            # 默认搜索所有存储库，并设置权重
            weights = {
                'default': 1.0,
                'documents': 1.2,
                'code': 1.0,
                'web_content': 0.8
            }
        
        # 跨存储库搜索
        results = self.multi_store_manager.search_across_stores(
            query, k=k, store_names=store_names, weights=weights
        )
        
        return results

    def get_rag_context(self, query: str, k: int = 5,
                        source_type: str = None, store_name: str = None) -> str:
        """获取RAG上下文，用于增强LLM的回答

        Args:
            query: 查询字符串
            k: 返回结果数量
            source_type: 源类型过滤
            store_name: 指定存储库名称

        Returns:
            格式化的RAG上下文字符串
        """
        documents = self.retrieve(query, k=k, source_type=source_type, store_name=store_name)

        if not documents:
            return ""

        # 构建上下文
        context_parts = []
        for i, doc in enumerate(documents, 1):
            source = doc.metadata.get("source", "未知源")
            title = doc.metadata.get("title", "")
            store_info = doc.metadata.get("store_name", "默认库")

            source_info = f"[资料 {i}] 来源: {source} (库: {store_info})"
            if title:
                source_info += f", 标题: {title}"

            context_parts.append(
                f"{source_info}\n内容:\n{doc.page_content}\n"
            )

        return "\n".join(context_parts)

    def get_statistics(self) -> Dict[str, Any]:
        """获取RAG系统统计信息

        Returns:
            统计信息字典
        """
        stores = self.multi_store_manager.list_stores()
        store_stats = {}
        
        for store_name in stores:
            store_stats[store_name] = {
                "document_count": self.multi_store_manager.get_store_document_count(store_name)
            }
        
        return {
            "total_stores": len(stores),
            "store_statistics": store_stats
        }

    def clear_all(self):
        """清空RAG系统中的所有数据"""
        stores = self.multi_store_manager.list_stores()
        for store_name in stores:
            self.multi_store_manager.clear_store(store_name)
        return {"success": True, "cleared_stores": stores}
    
    def clear_store(self, store_name: str) -> Dict[str, Any]:
        """清空指定的存储库
        
        Args:
            store_name: 存储库名称
        
        Returns:
            操作结果
        """
        success = self.multi_store_manager.clear_store(store_name)
        return {
            "success": success,
            "store_name": store_name
        }
    
    def list_stores(self) -> List[str]:
        """列出所有可用的存储库
        
        Returns:
            存储库名称列表
        """
        return self.multi_store_manager.list_stores()
    
    def create_store(self, store_name: str) -> Dict[str, Any]:
        """创建新的存储库
        
        Args:
            store_name: 存储库名称
        
        Returns:
            操作结果
        """
        try:
            self.multi_store_manager.get_vector_store(store_name)
            return {
                "success": True,
                "message": f"存储库 '{store_name}' 创建成功",
                "store_name": store_name
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }