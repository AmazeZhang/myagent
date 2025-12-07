# core/memory.py
from langchain_classic.memory import ConversationBufferMemory
import uuid
import json
import os
from datetime import datetime
from typing import List, Dict, Any, Optional

class MemoryManager:
    """文档记忆管理"""
    def __init__(self):
        self.documents = {}

    def add_document(self, path, name=None, preview=None, full_text_snippet=None):
        # 检查是否已经存在相同路径的文档
        for existing_doc_id, doc_info in self.documents.items():
            if doc_info.get("path") == path:
                # 如果文档已存在，返回现有的doc_id
                return existing_doc_id
        
        # 生成新的doc_id（使用路径的哈希值作为基础，确保唯一性）
        import hashlib
        path_hash = hashlib.md5(path.encode()).hexdigest()[:8]
        doc_id = path_hash
        
        # 如果doc_id已存在，添加后缀确保唯一性
        counter = 1
        original_doc_id = doc_id
        while doc_id in self.documents:
            doc_id = f"{original_doc_id}_{counter}"
            counter += 1
        
        self.documents[doc_id] = {
            "path": path,
            "name": name or path.split("/")[-1],
            "preview": preview or "",
            "full_text_snippet": full_text_snippet or "",
        }
        return doc_id

    def get_document(self, doc_id):
        return self.documents.get(doc_id, None)

    def get_all(self):
        return self.documents.values()

    def clear(self):
        self.documents = {}

    def get_relevant_documents(self, query: str, max_results: int = 5) -> List[Dict[str, Any]]:
        """根据查询获取相关文档
        
        Args:
            query: 查询字符串
            max_results: 返回的最大结果数量
            
        Returns:
            相关文档列表，按相关性排序
        """
        # 简单的相关性计算：检查查询词是否在文档内容中出现
        # 生产环境中可替换为更复杂的向量相似度计算
        results = []
        query_lower = query.lower()
        
        for doc_id, doc_info in self.documents.items():
            # 计算相关性得分
            score = 0
            # 检查文档名称
            if query_lower in doc_info["name"].lower():
                score += 2
            # 检查文档预览
            if query_lower in doc_info["preview"].lower():
                score += 1
            # 检查全文片段
            if query_lower in doc_info["full_text_snippet"].lower():
                score += 3
            
            if score > 0:
                results.append((score, doc_info))
        
        # 按相关性得分降序排序
        results.sort(key=lambda x: x[0], reverse=True)
        
        # 返回排序后的文档信息
        return [doc for _, doc in results[:max_results]]


class LongTermMemoryManager:
    """长期记忆管理器
    
    存储和检索重要信息，支持持久化到磁盘，使用关键词索引
    """
    def __init__(self, storage_path: str = "./data/long_term_memory"):
        self.storage_path = storage_path
        self.memories = []  # 内存中的长期记忆列表
        self.keywords_index = {}  # 关键词到记忆ID的索引
        self._ensure_storage_exists()
        self._load_memories()
    
    def _ensure_storage_exists(self):
        """确保存储目录存在"""
        os.makedirs(self.storage_path, exist_ok=True)
    
    def _load_memories(self):
        """从磁盘加载长期记忆"""
        memories_file = os.path.join(self.storage_path, "memories.json")
        if os.path.exists(memories_file):
            try:
                with open(memories_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.memories = data.get('memories', [])
                    self.keywords_index = data.get('keywords_index', {})
                print(f"已加载 {len(self.memories)} 条长期记忆")
            except Exception as e:
                print(f"加载长期记忆失败: {e}")
    
    def _save_memories(self):
        """将长期记忆保存到磁盘"""
        memories_file = os.path.join(self.storage_path, "memories.json")
        data = {
            'memories': self.memories,
            'keywords_index': self.keywords_index
        }
        try:
            with open(memories_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"保存长期记忆失败: {e}")
    
    def add_memory(self, content: str, importance: int = 3, keywords: List[str] = None, metadata: Dict[str, Any] = None):
        """添加一条长期记忆
        
        Args:
            content: 记忆内容
            importance: 重要性级别 (1-5, 5最高)
            keywords: 关键词列表，用于索引
            metadata: 额外的元数据
        
        Returns:
            记忆ID
        """
        memory_id = str(uuid.uuid4())
        memory = {
            'id': memory_id,
            'content': content,
            'importance': importance,
            'keywords': keywords or [],
            'metadata': metadata or {},
            'created_at': datetime.now().isoformat(),
            'last_accessed': datetime.now().isoformat(),
            'access_count': 0
        }
        
        # 添加到内存
        self.memories.append(memory)
        
        # 更新关键词索引
        for keyword in memory['keywords']:
            if keyword not in self.keywords_index:
                self.keywords_index[keyword] = []
            self.keywords_index[keyword].append(memory_id)
        
        # 持久化保存
        self._save_memories()
        
        return memory_id
    
    def extract_keywords(self, text: str) -> List[str]:
        """简单的关键词提取
        
        Args:
            text: 输入文本
        
        Returns:
            关键词列表
        """
        # 这里可以使用更复杂的NLP关键词提取算法
        # 简单实现：提取文本中的实体词
        import re
        # 去除标点和数字
        clean_text = re.sub(r'[^\u4e00-\u9fa5a-zA-Z\s]', '', text)
        # 简单分词
        words = clean_text.split()
        # 过滤短词
        keywords = [word for word in words if len(word) > 1]
        # 去重并限制数量
        return list(dict.fromkeys(keywords))[:10]
    
    def add_important_conversation(self, user_input: str, ai_output: str, importance_threshold: int = 3):
        """自动添加重要对话到长期记忆
        
        Args:
            user_input: 用户输入
            ai_output: AI输出
            importance_threshold: 重要性阈值
        """
        # 简单的重要性判断
        importance = self._calculate_importance(user_input, ai_output)
        
        if importance >= importance_threshold:
            # 提取关键词
            all_text = user_input + " " + ai_output
            keywords = self.extract_keywords(all_text)
            
            # 添加元数据
            metadata = {
                'user_input': user_input,
                'ai_output': ai_output,
                'source': 'conversation'
            }
            
            # 创建摘要作为记忆内容
            content = f"用户询问: {user_input}\n系统回答: {ai_output}"
            
            return self.add_memory(content, importance, keywords, metadata)
        
        return None
    
    def _calculate_importance(self, user_input: str, ai_output: str) -> int:
        """计算对话重要性
        
        Args:
            user_input: 用户输入
            ai_output: AI输出
        
        Returns:
            重要性级别 (1-5)
        """
        importance = 1
        
        # 基于内容长度
        if len(user_input) > 50 or len(ai_output) > 100:
            importance += 1
        
        # 基于关键词判断
        important_keywords = ["重要", "紧急", "记住", "保存", "注意", "关键", "必须", "需要"]
        for keyword in important_keywords:
            if keyword in user_input or keyword in ai_output:
                importance += 1
                break
        
        # 基于问题性质
        question_markers = ["如何", "什么是", "为什么", "哪里", "何时", "怎样"]
        for marker in question_markers:
            if marker in user_input:
                importance += 1
                break
        
        return min(importance, 5)  # 限制最大为5
    
    def get_relevant_memories(self, query: str, max_results: int = 5) -> List[Dict[str, Any]]:
        """获取与查询相关的长期记忆
        
        Args:
            query: 查询字符串
            max_results: 返回的最大结果数量
        
        Returns:
            相关记忆列表，按相关性和重要性排序
        """
        # 提取查询关键词
        query_keywords = self.extract_keywords(query)
        
        # 找出匹配的记忆
        relevant_memories = []
        memory_scores = {}
        
        # 通过关键词匹配
        for keyword in query_keywords:
            if keyword in self.keywords_index:
                for memory_id in self.keywords_index[keyword]:
                    # 找到对应的记忆
                    for memory in self.memories:
                        if memory['id'] == memory_id:
                            # 计算得分
                            if memory_id not in memory_scores:
                                memory_scores[memory_id] = 0
                            # 关键词匹配加分
                            memory_scores[memory_id] += 3
                            # 重要性加分
                            memory_scores[memory_id] += memory['importance'] * 0.5
                            # 最近访问加分
                            memory_scores[memory_id] += 1 / (memory['access_count'] + 1)
        
        # 基于内容相似度的简单匹配
        query_lower = query.lower()
        for memory in self.memories:
            if memory['id'] not in memory_scores:
                memory_scores[memory['id']] = 0
            
            content_lower = memory['content'].lower()
            if query_lower in content_lower:
                memory_scores[memory['id']] += 5
            
            # 检查元数据
            if 'user_input' in memory.get('metadata', {}):
                if query_lower in memory['metadata']['user_input'].lower():
                    memory_scores[memory['id']] += 2
            
            if 'ai_output' in memory.get('metadata', {}):
                if query_lower in memory['metadata']['ai_output'].lower():
                    memory_scores[memory['id']] += 1
        
        # 按得分排序
        sorted_memories = sorted(
            [(score, memory) for memory_id, score in memory_scores.items() 
             for memory in self.memories if memory['id'] == memory_id],
            key=lambda x: x[0],
            reverse=True
        )
        
        # 更新访问信息
        results = []
        for score, memory in sorted_memories[:max_results]:
            # 更新访问信息
            memory['last_accessed'] = datetime.now().isoformat()
            memory['access_count'] += 1
            results.append(memory.copy())  # 返回副本
        
        # 保存更新后的访问信息
        self._save_memories()
        
        return results
    
    def get_memory(self, memory_id: str) -> Optional[Dict[str, Any]]:
        """根据ID获取特定记忆"""
        for memory in self.memories:
            if memory['id'] == memory_id:
                # 更新访问信息
                memory['last_accessed'] = datetime.now().isoformat()
                memory['access_count'] += 1
                self._save_memories()
                return memory.copy()
        return None
    
    def clear(self):
        """清空所有长期记忆"""
        self.memories = []
        self.keywords_index = {}
        self._save_memories()


class ConversationMemoryManager:
    """对话记忆管理"""
    def __init__(self):
        self.memory = ConversationBufferMemory(return_messages=True)

    def save(self, user_input: str, ai_output: str):
        self.memory.save_context(
            {"input": user_input},
            {"output": ai_output}
        )

    def load(self):
        return self.memory.load_memory_variables({})["history"]

    def clear(self):
        self.memory.clear()
        
    def load_relevant_memory(self, query: str, max_length: int = 2000) -> List[Dict[str, Any]]:
        """根据相关性加载对话历史，而不是简单取最近的
        
        Args:
            query: 查询字符串
            max_length: 最大返回内容长度
            
        Returns:
            相关性排序后的对话历史
        """
        history = self.load()
        if not history:
            return []
        
        # 将历史消息转换为可处理的格式
        conversation_items = []
        for i in range(0, len(history), 2):
            # 假设历史消息是用户输入和AI回复成对出现
            user_msg = history[i].content if i < len(history) else ""
            ai_msg = history[i+1].content if i+1 < len(history) else ""
            
            # 计算相关性得分
            query_lower = query.lower()
            score = 0
            
            # 检查用户消息
            if query_lower in user_msg.lower():
                score += 2
            # 检查AI消息
            if query_lower in ai_msg.lower():
                score += 1
            
            conversation_items.append({
                "user": user_msg,
                "ai": ai_msg,
                "score": score,
                "length": len(user_msg) + len(ai_msg)
            })
        
        # 按相关性得分降序排序
        conversation_items.sort(key=lambda x: x["score"], reverse=True)
        
        # 选择最相关的对话，同时控制总长度
        selected_items = []
        total_length = 0
        
        for item in conversation_items:
            if total_length + item["length"] <= max_length:
                selected_items.append(item)
                total_length += item["length"]
            elif item["score"] > 0:
                # 如果是相关的但会超出长度限制，尝试截断
                remaining_space = max_length - total_length
                if remaining_space > 10:  # 确保有足够空间显示部分内容
                    # 截断用户和AI消息
                    user_truncated = item["user"][:remaining_space//2] + "..."
                    ai_truncated = item["ai"][:remaining_space//2] + "..."
                    
                    selected_items.append({
                        "user": user_truncated,
                        "ai": ai_truncated,
                        "score": item["score"],
                        "length": len(user_truncated) + len(ai_truncated)
                    })
                    break
        
        # 按时间顺序（原始顺序）返回
        selected_items.sort(key=lambda x: conversation_items.index(x))
        
        return selected_items