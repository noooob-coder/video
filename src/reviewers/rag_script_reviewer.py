"""
基于RAG的剧本审核器

使用语义相似度而非格式匹配来判断审核结果
"""
from typing import Tuple, Optional, List
import numpy as np
try:
    from sentence_transformers import SentenceTransformer
    from sklearn.metrics.pairwise import cosine_similarity
    HAS_SENTENCE_TRANSFORMERS = True
except ImportError:
    HAS_SENTENCE_TRANSFORMERS = False
from langchain_core.messages import SystemMessage, HumanMessage

from ..interfaces import IReviewer, ILLMProvider
from ..models import Script, ReviewStatus
from ..core import PromptManager, LangChainLLMProvider


class RAGScriptReviewer(IReviewer):
    """基于RAG的剧本审核器"""

    def __init__(self, config_path: Optional[str] = None, llm_provider: Optional[ILLMProvider] = None):
        """
        初始化审核器

        Args:
            config_path: 配置文件路径
            llm_provider: LLM提供者
        """
        self._llm_provider = llm_provider or LangChainLLMProvider("script_reviewer")
        self._prompt_manager = PromptManager()
        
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
        
        # 预定义的审核结果示例
        self._approved_examples = [
            "APPROVED",
            "剧本审核通过",
            "Script approved",
            "符合要求",
            "质量很好",
            "可以使用",
            "通过审核",
            "审核成功",
            "Script looks good",
            "Well structured",
            "Meets requirements",
            "Good quality script"
        ]
        
        self._rejected_examples = [
            "REJECTED",
            "审核未通过",
            "Script rejected",
            "不符合要求",
            "场景数量不够",
            "场景太多",
            "描述不清楚",
            "逻辑不连贯",
            "质量不达标",
            "Scene count exceeds",
            "Scene count is less",
            "Too many scenes",
            "Not enough scenes",
            "Vague descriptions",
            "Poor quality",
            "Lacks coherence"
        ]
        
        # 预计算示例的嵌入向量
        if self._embedding_model:
            self._approved_embeddings = self._embedding_model.encode(self._approved_examples)
            self._rejected_embeddings = self._embedding_model.encode(self._rejected_examples)
        else:
            self._approved_embeddings = None
            self._rejected_embeddings = None

    def review(self, script: Script) -> Tuple[ReviewStatus, str]:
        """审核剧本"""
        system_prompt = self._prompt_manager.get("script_reviewer")

        review_request = (
            f"主题：{script.theme}\n\n"
            f"剧本内容：\n{script.content}\n\n"
            f"场景数量：{len(script.scenes)}"
        )

        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=review_request)
        ]

        response = self._llm_provider.invoke(messages)
        return self._parse_result_with_rag(response)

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
        if result.startswith("> *Thought"):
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
                return ReviewStatus.APPROVED, "剧本审核通过"
            elif max_rejected_sim > threshold:
                # 尝试提取具体的拒绝原因
                feedback = self._extract_rejection_reason(response)
                return ReviewStatus.REJECTED, feedback
            else:
                # 相似度都很低，使用关键词匹配作为后备
                return self._keyword_classification(response)
                
        except Exception as e:
            print(f"[RAG ERROR] 语义分类失败: {e}")
            return self._keyword_classification(response)

    def _keyword_classification(self, response: str) -> Tuple[ReviewStatus, str]:
        """基于关键词的分类（后备方案）"""
        response_lower = response.lower()
        
        # 正面关键词
        approved_keywords = ['approved', 'pass', '通过', '符合', '可以', '好', 'good', 'meets']
        # 负面关键词
        rejected_keywords = ['rejected', 'fail', '拒绝', '不符合', '不够', '太多', '问题', 'exceed', 'less', 'poor']
        
        approved_score = sum(1 for keyword in approved_keywords if keyword in response_lower)
        rejected_score = sum(1 for keyword in rejected_keywords if keyword in response_lower)
        
        print(f"[KEYWORD DEBUG] 正面得分: {approved_score}, 负面得分: {rejected_score}")
        
        if approved_score > rejected_score and approved_score > 0:
            return ReviewStatus.APPROVED, "剧本审核通过"
        elif rejected_score > 0:
            feedback = self._extract_rejection_reason(response)
            return ReviewStatus.REJECTED, feedback
        else:
            return ReviewStatus.REJECTED, f"审核结果不明确，需要人工复核。原始响应: {response[:100]}"

    def _extract_rejection_reason(self, response: str) -> str:
        """提取拒绝原因"""
        # 尝试从响应中提取具体原因
        if ":" in response:
            parts = response.split(":", 1)
            if len(parts) > 1:
                reason = parts[1].strip()
                if reason:
                    return reason
        
        # 如果没有找到具体原因，返回通用消息
        if "scene" in response.lower() or "场景" in response:
            return "场景数量不符合要求"
        elif "description" in response.lower() or "描述" in response:
            return "场景描述不够详细"
        else:
            return f"剧本审核未通过: {response[:50]}..."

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