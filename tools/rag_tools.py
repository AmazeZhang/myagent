# tools/rag_tools.py
from typing import List, Dict, Any, Optional
from core.tool_base import BaseManusTool
import json

# RAGQueryTool类修复
class RAGQueryTool(BaseManusTool):
    """RAG查询工具"""
    
    name: str = "rag_query"
    description: str = "使用RAG知识库检索相关信息。支持指定存储库、返回结果数量和源类型过滤。用法: rag_query query=检索查询语句[, store=存储库名称][, k=返回结果数量][, source_type=源类型过滤]"
    rag_manager: Any

    def __init__(self, rag_manager):
        super().__init__(rag_manager=rag_manager)

# RAGAddDocumentTool类修复
class RAGAddDocumentTool(BaseManusTool):
    """添加文档到RAG知识库工具"""
    
    name: str = "rag_add_document"
    description: str = "添加文档到RAG知识库。支持指定存储库。用法: rag_add_document file_path=文档文件路径[, store=存储库名称]"
    rag_manager: Any
    
    def __init__(self, rag_manager):
        super().__init__(rag_manager=rag_manager)

# RAGListStoresTool类修复
class RAGListStoresTool(BaseManusTool):
    """列出所有可用的RAG存储库工具"""
    
    name: str = "rag_list_stores"
    description: str = "列出所有可用的RAG存储库。用法: rag_list_stores"
    rag_manager: Any
    
    def __init__(self, rag_manager):
        super().__init__(rag_manager=rag_manager)

# RAGCreateStoreTool类修复
class RAGCreateStoreTool(BaseManusTool):
    """创建新的RAG存储库工具"""
    
    name: str = "rag_create_store"
    description: str = "创建新的RAG存储库。用法: rag_create_store store_name=存储库名称"
    rag_manager: Any
    
    def __init__(self, rag_manager):
        super().__init__(rag_manager=rag_manager)

    def _format_result(self, status: str, message: str, details: dict = None) -> str:
        """格式化返回结果"""
        result = {
            "status": status,
            "message": message,
            "details": details or {}
        }
        return json.dumps(result, ensure_ascii=False)
    
    def _parse_q(self, q: str) -> dict:
        """解析查询参数"""
        params = {}
        for part in [p.strip() for p in q.split(",") if p.strip()]:
            if "=" in part:
                k, v = part.split("=", 1)
                params[k.strip()] = v.strip()
        return params
    
    def _run(self, query: str) -> str:
        """执行RAG查询"""
        params = self._parse_q(query)
        search_query = params.get("query")
        
        if not search_query:
            return self._format_result(
                status="failed",
                message="缺少必要的查询参数",
                details={
                    "error_type": "missing_parameters",
                    "suggestions": [
                        "请提供query参数",
                        "使用格式: rag_query query=您的查询语句[, store=存储库名称][, k=返回结果数量]"
                    ]
                }
            )
        
        try:
            # 获取参数
            k = int(params.get("k", 5))
            source_type = params.get("source_type")
            store_name = params.get("store")  # 新增: 指定存储库名称
            
            # 执行查询
            documents = self.rag_manager.retrieve(
                query=search_query, 
                k=k, 
                source_type=source_type,
                store_name=store_name
            )
            
            results = []
            for doc in documents:
                results.append({
                    "source": doc.metadata.get("source", "未知源"),
                    "store": doc.metadata.get("store_name", "默认库"),
                    "title": doc.metadata.get("title", ""),
                    "content": doc.page_content,
                    "metadata": doc.metadata
                })
            
            return self._format_result(
                status="success",
                message=f"成功检索到 {len(results)} 条相关文档",
                details={
                    "query": search_query,
                    "results_count": len(results),
                    "results": results,
                    "params_used": {
                        "k": k,
                        "source_type": source_type,
                        "store_name": store_name
                    }
                }
            )
        except Exception as e:
            return self._format_result(
                status="failed",
                message=f"RAG查询失败: {str(e)}",
                details={
                    "error_type": "query_error",
                    "error_message": str(e),
                    "suggestions": [
                        "检查查询参数格式",
                        "确认RAG知识库已正确初始化",
                        "尝试简化查询语句",
                        "确保指定的存储库名称存在"
                    ]
                }
            )

class RAGAddDocumentTool(BaseManusTool):
    """添加文档到RAG知识库工具"""
    
    name: str = "rag_add_document"
    description: str = "添加文档到RAG知识库。支持指定存储库。用法: rag_add_document file_path=文档文件路径[, store=存储库名称]"
    rag_manager: Any
    
    def __init__(self, rag_manager):
        super().__init__(rag_manager=rag_manager)
    
    def _format_result(self, status: str, message: str, details: dict = None) -> str:
        result = {
            "status": status,
            "message": message,
            "details": details or {}
        }
        return json.dumps(result, ensure_ascii=False)
    
    def _parse_q(self, q: str) -> dict:
        params = {}
        for part in [p.strip() for p in q.split(",") if p.strip()]:
            if "=" in part:
                k, v = part.split("=", 1)
                params[k.strip()] = v.strip()
        return params
    
    def _run(self, query: str) -> str:
        params = self._parse_q(query)
        file_path = params.get("file_path")
        store_name = params.get("store", "documents")  # 新增: 指定存储库，默认documents
        
        if not file_path:
            return self._format_result(
                status="failed",
                message="缺少必要的文件路径参数",
                details={
                    "error_type": "missing_parameters",
                    "suggestions": [
                        "请提供file_path参数",
                        "使用格式: rag_add_document file_path=您的文件路径[, store=存储库名称]"
                    ]
                }
            )
        
        try:
            result = self.rag_manager.add_document(file_path=file_path, store_name=store_name)
            
            if result["success"]:
                return self._format_result(
                    status="success",
                    message=f"文档已成功添加到存储库 '{store_name}'",
                    details={
                        "file_path": file_path,
                        "store_name": store_name,
                        "document_chunks": result["document_chunks"]
                    }
                )
            else:
                return self._format_result(
                    status="failed",
                    message="添加文档失败",
                    details={
                        "error": result.get("error", "未知错误")
                    }
                )
        except Exception as e:
            return self._format_result(
                status="failed",
                message=f"处理文档失败: {str(e)}",
                details={
                    "error_type": "processing_error",
                    "error_message": str(e)
                }
            )

class RAGListStoresTool(BaseManusTool):
    """列出所有可用的RAG存储库工具"""
    
    name: str = "rag_list_stores"
    description: str = "列出所有可用的RAG存储库。用法: rag_list_stores"
    rag_manager: Any
    
    def __init__(self, rag_manager):
        super().__init__(rag_manager=rag_manager)
    
    def _format_result(self, status: str, message: str, details: dict = None) -> str:
        result = {
            "status": status,
            "message": message,
            "details": details or {}
        }
        return json.dumps(result, ensure_ascii=False)
    
    def _run(self, query: str = "") -> str:
        try:
            stores = self.rag_manager.list_stores()
            stats = self.rag_manager.get_statistics()
            
            return self._format_result(
                status="success",
                message=f"发现 {len(stores)} 个可用存储库",
                details={
                    "stores": stores,
                    "statistics": stats
                }
            )
        except Exception as e:
            return self._format_result(
                status="failed",
                message=f"获取存储库列表失败: {str(e)}",
                details={
                    "error_type": "list_error",
                    "error_message": str(e)
                }
            )

class RAGCreateStoreTool(BaseManusTool):
    """创建新的RAG存储库工具"""
    
    name: str = "rag_create_store"
    description: str = "创建新的RAG存储库。用法: rag_create_store store_name=存储库名称"
    rag_manager: Any
    
    def __init__(self, rag_manager):
        super().__init__(rag_manager=rag_manager)
    
    def _format_result(self, status: str, message: str, details: dict = None) -> str:
        result = {
            "status": status,
            "message": message,
            "details": details or {}
        }
        return json.dumps(result, ensure_ascii=False)
    
    def _parse_q(self, q: str) -> dict:
        params = {}
        for part in [p.strip() for p in q.split(",") if p.strip()]:
            if "=" in part:
                k, v = part.split("=", 1)
                params[k.strip()] = v.strip()
        return params
    
    def _run(self, query: str) -> str:
        params = self._parse_q(query)
        store_name = params.get("store_name")
        
        if not store_name:
            return self._format_result(
                status="failed",
                message="缺少必要的存储库名称参数",
                details={
                    "error_type": "missing_parameters",
                    "suggestions": [
                        "请提供store_name参数",
                        "使用格式: rag_create_store store_name=您的存储库名称"
                    ]
                }
            )
        
        try:
            result = self.rag_manager.create_store(store_name=store_name)
            
            if result["success"]:
                return self._format_result(
                    status="success",
                    message=result["message"],
                    details={
                        "store_name": store_name
                    }
                )
            else:
                return self._format_result(
                    status="failed",
                    message="创建存储库失败",
                    details={
                        "error": result.get("error", "未知错误")
                    }
                )
        except Exception as e:
            return self._format_result(
                status="failed",
                message=f"创建存储库失败: {str(e)}",
                details={
                    "error_type": "creation_error",
                    "error_message": str(e)
                }
            )