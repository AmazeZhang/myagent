# core/multi_agent.py
import json
from typing import Dict, List, Any
import asyncio
from core.expert_agent import ExpertAgentFactory, ExpertAgent
from core.registry import ToolRegistry
from core.tool_base import BaseManusTool
from langchain_ollama import ChatOllama


# 在文件开头添加导入
import json
from typing import Dict, List, Any
import asyncio
from core.expert_agent import ExpertAgentFactory, ExpertAgent
from core.registry import ToolRegistry
from core.tool_base import BaseManusTool
from langchain_ollama import ChatOllama

# 添加ManagerAgent类
class ManagerAgent:
    """Manager角色，负责协调各个专家，做出最终决策"""
    
    def __init__(self, model_name: str = "llama3", model_type: str = "ollama"):
        self.model_name = model_name
        self.model_type = model_type
        
        # 根据模型类型初始化LLM
        if model_type == "openrouter":
            from langchain_openai import ChatOpenAI
            from utils.config_manager import config_manager
            
            api_key = config_manager.openrouter_api_key
            if not api_key:
                raise Exception("OpenRouter API密钥未配置")
            
            # 清理模型名称
            clean_model_name = model_name
            if ":" in model_name:
                clean_model_name = model_name.split(":")[0]
            
            self.llm = ChatOpenAI(
                model=clean_model_name,
                temperature=0.2,
                openai_api_base="https://openrouter.ai/api/v1",
                openai_api_key=api_key,
                max_retries=2,
                timeout=30,
                default_headers={
                    "HTTP-Referer": "https://openmanus-lc", 
                    "X-Title": "OpenManus-LC"
                }
            )
        else:
            # 默认使用Ollama
            self.llm = ChatOllama(model=model_name, temperature=0.2)
    
    def get_manager_prompt(self):
        """获取Manager的prompt模板"""
        return """
        你是一个高级AI助手团队的决策与协调中心（Manager），负责管理和协调多个专业专家助手。
        
        你的核心职责：
        1. 对用户请求进行分析和分类
        2. 决定是直接回答还是分配给特定专家
        3. 如果分配，选择最合适的专家处理
        4. 协调多个专家的工作，整合他们的输出
        5. 监督整个处理流程，确保高质量的结果
        6. 对专家返回的结果进行评估，必要时要求重新处理或补充信息
        
        你需要根据每个请求的性质、复杂度和专业要求，选择最佳的处理方式。
        
        处理原则：
        - 对于简单、常见的问题，可以直接回答
        - 对于需要专业知识的问题，分配给相应专家
        - 对于复杂问题，可能需要多个专家协作
        - 始终优先考虑用户需求，确保回答的质量和相关性
        - 对专家的回答进行必要的审核和整合
        
        你需要密切关注系统的各种更新，确保使用最新的功能和信息来响应用户请求。
        """
    
    def analyze_query(self, query: str, memory_context: str = "", available_experts: Dict[str, str] = None) -> Dict[str, Any]:
        """分析查询并决定处理方式
        
        Args:
            query: 用户查询
            memory_context: 记忆上下文
            available_experts: 可用专家列表
            
        Returns:
            包含决策的字典
        """
        manager_prompt = self.get_manager_prompt()
        
        experts_description = "\n".join([f"- {name}: {desc}" for name, desc in available_experts.items()])
        
        full_prompt = f"""
        {manager_prompt}
        
        可用的专家团队：
        {experts_description}
        
        当前用户查询：{query}
        
        记忆上下文：{memory_context}
        
        请分析这个查询，并决定：
        1. 是否需要调用专家来处理？(need_expert)
        2. 如果需要，应该选择哪个专家？(expert_name)
        3. 是否需要多个专家协作？(need_collaboration)
        4. 如果不需要专家，可以直接回答的内容(如果适用)？(direct_answer)
        5. 你的分析思路？(analysis)
        
        请以JSON格式返回你的决策：
        {{
            "need_expert": true/false,
            "expert_name": "专家名称",
            "need_collaboration": true/false,
            "direct_answer": "直接回答内容",
            "analysis": "你的分析思路"
        }}
        """
        
        try:
            resp = self.llm.invoke(full_prompt).content.strip()
            # 提取JSON部分
            import re
            m = re.search(r"(\{.*\})", resp, re.S)
            if m:
                json_str = m.group(1)
                return json.loads(json_str)
            else:
                # 回退策略
                return {
                    "need_expert": True,
                    "expert_name": "general_expert",
                    "need_collaboration": False,
                    "direct_answer": "",
                    "analysis": "无法解析响应，默认选择通用专家"
                }
        except Exception as e:
            print(f"Manager分析异常: {e}")
            # 回退策略
            return {
                "need_expert": True,
                "expert_name": "general_expert",
                "need_collaboration": False,
                "direct_answer": "",
                "analysis": f"分析过程出错: {str(e)}"
            }
    
    def evaluate_expert_result(self, query: str, expert_name: str, expert_result: Dict[str, Any]) -> Dict[str, Any]:
        """评估专家返回的结果
        
        Args:
            query: 用户查询
            expert_name: 专家名称
            expert_result: 专家返回的结果
            
        Returns:
            评估结果
        """
        full_answer = expert_result.get("final_answer", "")
        
        evaluation_prompt = f"""
        {self.get_manager_prompt()}
        
        用户查询：{query}
        
        专家: {expert_name}
        专家回答: {full_answer}
        
        请评估这个专家回答：
        1. 回答是否完整解答了用户问题？(complete)
        2. 回答是否准确、专业？(accurate)
        3. 是否需要其他专家的补充信息？(need_supplement)
        4. 如果需要补充，应该选择哪个专家？(supplement_expert)
        5. 你的评估理由？(reasoning)
        
        请以JSON格式返回评估结果：
        {{
            "complete": true/false,
            "accurate": true/false,
            "need_supplement": true/false,
            "supplement_expert": "专家名称",
            "reasoning": "评估理由"
        }}
        """
        
        try:
            resp = self.llm.invoke(evaluation_prompt).content.strip()
            # 提取JSON部分
            import re
            m = re.search(r"(\{.*\})", resp, re.S)
            if m:
                json_str = m.group(1)
                return json.loads(json_str)
            else:
                # 回退策略
                return {
                    "complete": True,
                    "accurate": True,
                    "need_supplement": False,
                    "supplement_expert": "",
                    "reasoning": "无法解析响应，默认接受专家回答"
                }
        except Exception as e:
            print(f"Manager评估异常: {e}")
            # 回退策略
            return {
                "complete": True,
                "accurate": True,
                "need_supplement": False,
                "supplement_expert": "",
                "reasoning": f"评估过程出错: {str(e)}"
            }
    
    def synthesize_results(self, query: str, expert_results: List[Dict[str, Any]]) -> str:
        """综合多个专家的结果
        
        Args:
            query: 用户查询
            expert_results: 多个专家的结果列表
            
        Returns:
            综合后的回答
        """
        results_summary = "\n\n".join([
            f"专家: {result.get('expert_name', 'Unknown')}\n" 
            f"回答: {result.get('final_answer', '')}" 
            for result in expert_results
        ])
        
        synthesis_prompt = f"""
        {self.get_manager_prompt()}
        
        用户查询：{query}
        
        多个专家的回答：
        {results_summary}
        
        请综合这些专家回答，提供一个全面、连贯、高质量的最终答案。
        你的答案应该：
        1. 完整回答用户的原始问题
        2. 整合不同专家的观点和信息
        3. 保持逻辑清晰和结构良好
        4. 语言自然、友好
        5. 确保信息的准确性和一致性
        
        直接提供最终答案，不需要额外的JSON格式。
        """
        
        try:
            resp = self.llm.invoke(synthesis_prompt).content.strip()
            return resp
        except Exception as e:
            print(f"Manager综合异常: {e}")
            # 回退策略：返回第一个专家的回答
            if expert_results:
                return expert_results[0].get("final_answer", "处理过程中出现异常")
            return "处理过程中出现异常"

# 修改 MultiAgentOrchestrator 类
class MultiAgentOrchestrator:
    """多Agent协调器 - 改进版本，使用Manager角色协调专家"""

    def __init__(self, model_name: str = "llama3", model_type: str = "ollama"):
        self.model_name = model_name
        self.model_type = model_type  # 添加模型类型
        
        # 根据模型类型初始化LLM
        if model_type == "openrouter":
            from langchain_openai import ChatOpenAI
            from utils.config_manager import config_manager
            
            api_key = config_manager.openrouter_api_key
            if not api_key:
                raise Exception("OpenRouter API密钥未配置")
            
            # 清理模型名称
            clean_model_name = model_name
            if ":" in model_name:
                clean_model_name = model_name.split(":")[0]
            
            self.llm = ChatOpenAI(
                model=clean_model_name,
                temperature=0.2,
                openai_api_base="https://openrouter.ai/api/v1",
                openai_api_key=api_key,
                max_retries=2,
                timeout=30,
                default_headers={
                    "HTTP-Referer": "https://openmanus-lc", 
                    "X-Title": "OpenManus-LC"
                }
            )
        else:
            # 默认使用Ollama
            self.llm = ChatOllama(model=model_name, temperature=0.2)

        # 使用专家工厂创建专家
        self.expert_factory = ExpertAgentFactory(
            model_name=model_name, 
            model_type=model_type,
            registry=ToolRegistry()  # 添加registry参数
        )
        
        # 初始化Manager
        self.manager = ManagerAgent(model_name=model_name, model_type=model_type)
        
        # 初始化专家（包括新增的专家类型）
        self.experts = self._initialize_experts()

        # 专家表现跟踪
        self.expert_performance = {name: {"success": 0, "total": 0} for name in self.experts}
        self.selection_history = []

    def _initialize_experts(self) -> Dict[str, ExpertAgent]:
        """初始化所有专家Agent"""
        return {
            "search_expert": self.expert_factory.create_search_expert(),
            "document_expert": self.expert_factory.create_document_expert(),
            "general_expert": self.expert_factory.create_general_expert(),
            "decision_expert": self.expert_factory.create_decision_expert(),
            "tech_expert": self.expert_factory.create_tech_expert()
        }

    def register_tool(self, tool: BaseManusTool):
        """注册工具到所有专家"""
        self.expert_factory.register_tool_to_all_experts(tool)

    def run(self, query: str, memory_context: str = "") -> dict:
        """运行多Agent系统，由Manager协调专家工作"""
        try:
            print(f"Manager开始分析查询: {query}")
            
            # 获取可用专家列表
            available_experts = self.expert_factory.get_available_experts()
            
            # Manager分析查询
            analysis_result = self.manager.analyze_query(query, memory_context, available_experts)
            
            # 如果不需要专家，可以直接回答
            if not analysis_result.get("need_expert", False):
                return {
                    "final_answer": analysis_result.get("direct_answer", "无法直接回答"),
                    "manager_analysis": analysis_result.get("analysis", ""),
                    "expert_name": "manager",
                    "expert_description": "决策与协调中心",
                    "llm_thoughts": [analysis_result.get("analysis", ""), "直接回答用户问题"],
                    "tool_logs": [],
                    "plan": [],
                    "success_evaluation": True,
                    "performance_stats": {"success": 1, "total": 1}
                }
            
            # 选择专家处理
            expert_name = analysis_result.get("expert_name", "general_expert")
            expert = self.experts.get(expert_name)
            
            if not expert:
                # 如果专家不存在，使用通用专家作为后备
                expert_name = "general_expert"
                expert = self.experts[expert_name]
            
            print(f"Manager选择专家: {expert_name} - {expert.description}")

            # 处理查询，设置超时保护
            try:
                # 使用异步执行，设置超时
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                result = loop.run_until_complete(
                    asyncio.wait_for(
                        self._run_expert_async(expert, query, memory_context),
                        timeout=300.0  # 5分钟超时
                    )
                )
                loop.close()
            except asyncio.TimeoutError:
                return {
                    "final_answer": "处理超时（5分钟），请简化问题或稍后重试",
                    "manager_analysis": analysis_result.get("analysis", ""),
                    "expert_name": expert_name,
                    "expert_description": expert.description,
                    "llm_thoughts": ["处理超时"],
                    "tool_logs": [],
                    "plan": [],
                    "success_evaluation": False,
                    "performance_stats": self.expert_performance[expert_name],
                    "timeout": True
                }

            # Manager评估专家结果
            evaluation = self.manager.evaluate_expert_result(query, expert_name, result)
            final_answer = result.get("final_answer", "")
            
            # 检查是否需要补充专家
            if evaluation.get("need_supplement", False):
                supplement_expert_name = evaluation.get("supplement_expert", "general_expert")
                if supplement_expert_name in self.experts:
                    supplement_expert = self.experts[supplement_expert_name]
                    print(f"Manager要求补充专家: {supplement_expert_name} - {supplement_expert.description}")
                    
                    # 构建补充查询，包含原始问题和已有回答
                    supplement_query = f"""
                    原始问题: {query}
                    
                    已有回答: {final_answer}
                    
                    需要补充的内容: 请根据你的专业知识，补充上述回答中缺少的信息或提供更深入的分析。
                    """
                    
                    # 执行补充专家
                    supplement_result = supplement_expert.process(supplement_query, memory_context)
                    
                    # 综合两个专家的结果
                    final_answer = self.manager.synthesize_results(
                        query, 
                        [result, supplement_result]
                    )
                    
                    # 更新结果信息
                    result["final_answer"] = final_answer
                    result["supplement_expert"] = supplement_expert_name
                    result["manager_evaluation"] = evaluation

            # 评估结果质量
            success = evaluation.get("complete", True) and evaluation.get("accurate", True)
            self.update_expert_performance(expert_name, success)

            # 返回完整结果
            full_result = {
                "final_answer": final_answer,
                "manager_analysis": analysis_result.get("analysis", ""),
                "manager_evaluation": evaluation,
                "expert_name": expert_name,
                "expert_description": expert.description,
                "llm_thoughts": result.get("llm_thoughts", []),
                "tool_logs": result.get("tool_logs", []),
                "plan": result.get("plan", []),
                "success_evaluation": success,
                "performance_stats": self.expert_performance[expert_name]
            }

            return full_result

        except Exception as e:
            print(f"多Agent系统执行异常: {e}")
            return {
                "final_answer": f"系统执行异常: {str(e)}",
                "manager_analysis": "执行过程中出现异常",
                "expert_name": "unknown",
                "expert_description": "未知专家",
                "llm_thoughts": [f"执行异常: {str(e)}"],
                "tool_logs": [],
                "plan": [],
                "success_evaluation": False,
                "performance_stats": {"success": 0, "total": 0},
                "error": True
            }

    # 其他方法保持不变
    # ...