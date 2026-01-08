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
        
        if self._embedding_model and self._approved_embeddings is not None:
            # 使用语义相似度
            return self._semantic_classification(cleaned_response)
        else:
            # 降级到关键词匹配
            return self._keyword_classification(cleaned_response)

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
        if not HAS_SENTENCE_TRANSFORMERS:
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
            
            # 设置阈值
            threshold = 0.3
            
            print(f"[RAG DEBUG] 响应: '{response[:50]}...'")
            print(f"[RAG DEBUG] 正面相似度: {max_approved_sim:.3f}, 负面相似度: {max_rejected_sim:.3f}")
            
            if max_approved_sim > threshold and max_approved_sim > max_rejected_sim:
                return ReviewStatus.APPROVED, self._get_approved_message()
            elif max_rejected_sim > threshold and max_rejected_sim > max_approved_sim:
                # 尝试提取具体的拒绝原因
                feedback = self._extract_rejection_reason(response)
                return ReviewStatus.REJECTED, feedback
            else:
                # 相似度都很低或相等，使用关键词匹配作为后备
                return self._keyword_classification(response)
                
        except Exception as e:
            print(f"[RAG ERROR] 语义分类失败: {e}")
            return self._keyword_classification(response)

    def _keyword_classification(self, response: str) -> Tuple[ReviewStatus, str]:
        """基于关键词的分类（后备方案）"""
        response_lower = response.lower()
        
        # 通用关键词
        approved_keywords = ['approved', 'pass', '通过', '符合', '可以', '好', 'good', 'meets', '合理', '合适']
        rejected_keywords = ['rejected', 'fail', '拒绝', '不符合', '不够', '太多', '问题', 'exceed', 'less', 'poor', '不合理', '不合适']
        
        approved_score = sum(1 for keyword in approved_keywords if keyword in response_lower)
        rejected_score = sum(1 for keyword in rejected_keywords if keyword in response_lower)
        
        print(f"[KEYWORD DEBUG] 正面得分: {approved_score}, 负面得分: {rejected_score}")
        
        if approved_score > rejected_score and approved_score > 0:
            return ReviewStatus.APPROVED, self._get_approved_message()
        elif rejected_score > 0:
            feedback = self._extract_rejection_reason(response)
            return ReviewStatus.REJECTED, feedback
        else:
            return ReviewStatus.REJECTED, f"审核结果不明确，需要人工复核。原始响应: {response[:100]}"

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