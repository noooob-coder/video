"""
生产环境RAG审核器

结合传统方法和RAG方法的优势，提供最佳的审核体验
"""
from typing import Tuple, Optional, Dict, List
from ..reviewers.script_reviewer import ScriptReviewer
from ..reviewers.rag_script_reviewer import RAGScriptReviewer
from ..models import Script, ReviewStatus


class ProductionRAGReviewer:
    """生产环境RAG审核器"""
    
    def __init__(self, config_path: Optional[str] = None):
        """初始化混合审核器"""
        self.traditional_reviewer = ScriptReviewer(config_path)
        self.rag_reviewer = RAGScriptReviewer(config_path)
        
        # 审核统计
        self.stats = {
            "total_reviews": 0,
            "traditional_success": 0,
            "rag_success": 0,
            "format_issues": 0
        }
    
    def review(self, script: Script) -> Tuple[ReviewStatus, str]:
        """混合审核策略"""
        self.stats["total_reviews"] += 1
        
        # 首先调用LLM获取原始响应
        system_prompt = self.traditional_reviewer._prompt_manager.get("script_reviewer")
        review_request = (
            f"主题：{script.theme}\n\n"
            f"剧本内容：\n{script.content}\n\n"
            f"场景数量：{len(script.scenes)}"
        )
        
        from langchain_core.messages import SystemMessage, HumanMessage
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=review_request)
        ]
        
        response = self.traditional_reviewer._llm_provider.invoke(messages)
        
        # 尝试传统解析
        traditional_status, traditional_feedback = self.traditional_reviewer._parse_result(response)
        
        # 检查是否是格式问题
        if "审核结果不明确" in traditional_feedback:
            self.stats["format_issues"] += 1
            # 使用RAG方法
            rag_status, rag_feedback = self.rag_reviewer._parse_result_with_rag(response)
            self.stats["rag_success"] += 1
            
            print(f"[HYBRID] 传统方法失败，RAG救援: {response[:50]}... → {rag_status}")
            return rag_status, rag_feedback
        else:
            self.stats["traditional_success"] += 1
            return traditional_status, traditional_feedback
    
    def get_stats(self) -> Dict:
        """获取审核统计信息"""
        if self.stats["total_reviews"] > 0:
            self.stats["traditional_success_rate"] = self.stats["traditional_success"] / self.stats["total_reviews"]
            self.stats["rag_usage_rate"] = self.stats["rag_success"] / self.stats["total_reviews"]
            self.stats["format_issue_rate"] = self.stats["format_issues"] / self.stats["total_reviews"]
        
        return self.stats.copy()
    
    def optimize_prompts(self):
        """基于统计数据优化提示词"""
        stats = self.get_stats()
        
        if stats.get("format_issue_rate", 0) > 0.3:  # 超过30%格式问题
            print("[OPTIMIZATION] 检测到高格式问题率，建议优化提示词:")
            print("1. 在提示词中强调输出格式")
            print("2. 提供更多格式示例")
            print("3. 考虑使用结构化输出")
            
            # 自动优化提示词
            improved_prompt = self._generate_improved_prompt()
            return improved_prompt
        
        return None
    
    def _generate_improved_prompt(self) -> str:
        """生成改进的提示词"""
        return """
You are a professional script reviewer. You MUST respond in EXACTLY one of these formats:

✅ If approved: "APPROVED"
❌ If rejected: "REJECTED: [specific reason]"

CRITICAL: Do not add any other text, explanations, or thinking process. Just the exact format above.

Examples:
- Good: "APPROVED"
- Good: "REJECTED: Scene count exceeds the 5-8 scene range"
- Bad: "The script looks good, I think it's approved"
- Bad: "> *Thinking* This script is fine. APPROVED"

Review Standards:
1. Scene Count: Must be 5-8 scenes (CRITICAL)
2. Visual Feasibility: Each scene must have clear visual imagery
3. Logical Coherence: Scenes must connect logically
4. Description Quality: Scenes must be specific and detailed
"""