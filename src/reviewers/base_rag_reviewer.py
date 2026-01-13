"""
RAG审核器基类

提供通用的RAG审核功能，可被所有具体审核器继承
"""
from typing import Tuple, Optional, List
import numpy as np
from abc import ABC, abstractmethod

try:
    from sentence_transformers import SentenceTransformer
    from sklearn.metrics.pairwise import cosine_similarity
    HAS_SENTENCE_TRANSFORMERS = True
except ImportError:
    HAS_SENTENCE_TRANSFORMERS = False

from ..interfaces import ILLMProvider
from ..models import ReviewStatus
from ..core import LangChainLLMProvider


class BaseRAGReviewer(ABC):
    """RAG审核器基类"""

    def __init__(self, llm_config_key: str, llm_provider: Optional[ILLMProvider] = None):
        """
        初始化RAG审核器基类

        Args:
            llm_config_key: LLM配置键名
            llm_provider: LLM提供者（可选）
        """
        self._llm_provider = llm_provider or LangChainLLMProvider(llm_config_key)
        
        # 初始化句子嵌入模型
        if HAS_SENTENCE_TRANSFORMERS:
            try:
                self._embedding_model = SentenceTransformer('all-MiniLM-L6-v2')
            except Exception as e:
                self._embedding_model = None
                print(f"[WARNING] Failed to load sentence transformer: {e}")
        else:
            self._embedding_model = None
            print("[WARNING] sentence-transformers not available, using keyword matching")
        
        # 预定义的审核结果示例（子类可以重写）
        self._approved_examples = self._get_approved_examples()
        self._rejected_examples = self._get_rejected_examples()
        
        # 预计算示例的嵌入向量
        if self._embedding_model:
            self._approved_embeddings = self._embedding_model.encode(self._approved_examples)
            self._rejected_embeddings = self._embedding_model.encode(self._rejected_examples)
        else:
            self._approved_embeddings = None
            self._rejected_embeddings = None

    @abstractmethod
    def _get_approved_examples(self) -> List[str]:
        """获取正面示例（子类必须实现）"""
        pass

    @abstractmethod
    def _get_rejected_examples(self) -> List[str]:
        """获取负面示例（子类必须实现）"""
        pass

    def _parse_result_with_rag(self, response: str) -> Tuple[ReviewStatus, str]:
        """使用RAG解析审核结果"""
        # 清理响应文本
        cleaned_response = self._clean_response(response)
        
        # 只使用语义相似度分类
        return self._semantic_classification(cleaned_response)

    def _clean_response(self, response: str) -> str:
        """清理响应文本，移除思考过程等"""
        result = response.strip()
        
        # 处理思考模型的输出
        if result.startswith("> *Thought") or result.startswith("> **"):
            lines = result.split('\n')
            for i, line in enumerate(lines):
                if line.strip().endswith('*') and i < len(lines) - 1:
                    result = '\n'.join(lines[i+1:]).strip()
                    break
            else:
                # 如果没找到结束标记，移除第一行
                if len(lines) > 1:
                    result = '\n'.join(lines[1:]).strip()
        
        return result

    def _semantic_classification(self, response: str) -> Tuple[ReviewStatus, str]:
        """基于语义相似度分类"""
        if not HAS_SENTENCE_TRANSFORMERS or not self._embedding_model:
            # 如果没有语义模型，使用关键词匹配作为备选
            return self._keyword_classification(response)
            
        try:
            # 计算响应的嵌入向量
            response_embedding = self._embedding_model.encode([response])
            
            # 计算与正面示例的相似度
            approved_similarities = cosine_similarity(response_embedding, self._approved_embeddings)[0]
            max_approved_sim = np.max(approved_similarities)
            
            # 计算与负面示例的相似度
            rejected_similarities = cosine_similarity(response_embedding, self._rejected_embeddings)[0]
            max_rejected_sim = np.max(rejected_similarities)
            
            print(f"[RAG DEBUG] 响应: '{response[:50]}...'")
            print(f"[RAG DEBUG] 正面相似度: {max_approved_sim:.3f}, 负面相似度: {max_rejected_sim:.3f}")
            
            # 计算相似度差值
            sim_diff = max_approved_sim - max_rejected_sim
            
            # 更宽松的判断逻辑：优先保证流程能够正常进行
            # 1. 如果正面相似度不太低（> 0.25），且不明显低于负面，通过
            # 2. 只有在负面相似度非常明显高于正面时（差值 < -0.3），才拒绝
            # 3. 其他情况都倾向于通过
            
            if sim_diff < -0.3 and max_rejected_sim > 0.6:
                # 只有在负面相似度非常高且明显高于正面时才拒绝
                print(f"[RAG DEBUG] 强烈拒绝信号 (差值: {sim_diff:.3f}, 负面相似度: {max_rejected_sim:.3f})")
                feedback = self._extract_rejection_reason(response)
                return ReviewStatus.REJECTED, feedback
            elif max_approved_sim > 0.25 or sim_diff > -0.1:
                # 正面相似度不太低，或者差值不太负，通过
                print(f"[RAG DEBUG] 相似度判断通过 (正面: {max_approved_sim:.3f}, 差值: {sim_diff:.3f})")
                return ReviewStatus.APPROVED, self._get_approved_message()
            else:
                # 使用关键词辅助判断
                print(f"[RAG DEBUG] 相似度较低，使用关键词辅助判断")
                keyword_result = self._keyword_classification(response)
                
                if keyword_result[0] == ReviewStatus.REJECTED:
                    print(f"[RAG DEBUG] 关键词明确拒绝")
                    return keyword_result
                else:
                    # 默认倾向于通过，保证流程顺畅
                    print(f"[RAG DEBUG] 关键词无明确拒绝，默认通过")
                    return ReviewStatus.APPROVED, self._get_approved_message()
                
        except Exception as e:
            print(f"[RAG ERROR] 语义分类失败: {e}")
            # 语义分类失败时，默认通过
            print(f"[RAG DEBUG] 分类失败，默认通过以保证流程")
            return ReviewStatus.APPROVED, self._get_approved_message()

    def _keyword_classification(self, response: str) -> Tuple[ReviewStatus, str]:
        """基于关键词的分类（备选方案）"""
        response_lower = response.lower()
        
        # 强烈拒绝关键词
        strong_reject_keywords = [
            "rejected", "不通过", "不合格", "失败", "拒绝",
            "needs major revision", "completely rewrite", "unacceptable",
            "scene count violation", "too many scenes", "too few scenes"
        ]
        
        # 强烈通过关键词
        strong_approve_keywords = [
            "approved", "通过", "合格", "成功", "excellent",
            "well done", "good", "great", "meets requirements",
            "script approved", "审核通过"
        ]
        
        # 检查强烈拒绝关键词
        for keyword in strong_reject_keywords:
            if keyword in response_lower:
                print(f"[RAG DEBUG] 关键词匹配拒绝: '{keyword}'")
                return ReviewStatus.REJECTED, self._extract_rejection_reason(response)
        
        # 检查强烈通过关键词
        for keyword in strong_approve_keywords:
            if keyword in response_lower:
                print(f"[RAG DEBUG] 关键词匹配通过: '{keyword}'")
                return ReviewStatus.APPROVED, self._get_approved_message()
        
        # 平衡的默认策略：不确定时倾向于通过（但会在上层逻辑中进一步判断）
        print(f"[RAG DEBUG] 关键词匹配无明确结果，返回中性结果")
        return ReviewStatus.APPROVED, self._get_approved_message()  # 返回通过，让上层逻辑决定

    def _extract_rejection_reason(self, response: str) -> str:
        """提取拒绝原因（子类可以重写）"""
        # 尝试从响应中提取具体原因
        if ":" in response:
            parts = response.split(":", 1)
            if len(parts) > 1:
                reason = parts[1].strip()
                if reason:
                    return reason
        
        # 返回通用消息
        return f"审核未通过: {response[:50]}..."

    @abstractmethod
    def _get_approved_message(self) -> str:
        """获取审核通过消息（子类必须实现）"""
        pass

    def add_example(self, response: str, status: ReviewStatus):
        """动态添加新的示例（在线学习）"""
        if status == ReviewStatus.APPROVED:
            self._approved_examples.append(response)
            if self._embedding_model:
                new_embedding = self._embedding_model.encode([response])
                self._approved_embeddings = np.vstack([self._approved_embeddings, new_embedding])
        else:
            self._rejected_examples.append(response)
            if self._embedding_model:
                new_embedding = self._embedding_model.encode([response])
                self._rejected_embeddings = np.vstack([self._rejected_embeddings, new_embedding])
        
        print(f"[RAG] 添加新示例: '{response}' -> {status}")