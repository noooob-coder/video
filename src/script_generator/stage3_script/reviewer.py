"""
剧本审核器

遵循SOLID原则：
- 单一职责：只负责剧本审核
- 依赖反转：依赖接口而非具体实现
"""
from typing import Tuple, Optional
from langchain_core.messages import SystemMessage, HumanMessage

from ...interfaces import IReviewer, ILLMProvider
from ...models import Script, ReviewStatus
from ...core import PromptManager, LangChainLLMProvider


class ScriptReviewer(IReviewer):
    """剧本审核器"""

    def __init__(self, config_path: Optional[str] = None, llm_provider: Optional[ILLMProvider] = None):
        """
        初始化审核器

        Args:
            config_path: 配置文件路径（可选，保持与其他审核器一致）
            llm_provider: LLM提供者（可选，默认使用script_reviewer配置）
        """
        self._llm_provider = llm_provider or LangChainLLMProvider("script_reviewer")
        self._prompt_manager = PromptManager()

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
        return self._parse_result(response)

    def _parse_result(self, response: str) -> Tuple[ReviewStatus, str]:
        """解析审核结果"""
        result = response.strip()
        
        # 处理 gpt-5.1-thinking-all 模型的思考过程输出
        # 移除 "> *Thought for..." 这样的思考过程前缀
        if result.startswith("> *Thought"):
            # 找到思考过程结束的位置，通常是 "*" 后面跟着实际响应
            lines = result.split('\n')
            for i, line in enumerate(lines):
                if line.strip().endswith('*') and i < len(lines) - 1:
                    # 从下一行开始是实际响应
                    result = '\n'.join(lines[i+1:]).strip()
                    break
            else:
                # 如果没找到结束标记，尝试在所有行中查找APPROVED或REJECTED
                for line in lines:
                    line = line.strip()
                    if line.upper().startswith('APPROVED') or line.upper().startswith('REJECTED'):
                        result = line
                        break
                else:
                    # 如果还是没找到，移除第一行思考过程，取剩余内容
                    if len(lines) > 1:
                        result = '\n'.join(lines[1:]).strip()
        
        # 如果结果中包含多行，尝试找到包含APPROVED或REJECTED的行
        if '\n' in result:
            lines = result.split('\n')
            for line in lines:
                line = line.strip()
                if line.upper().startswith('APPROVED') or line.upper().startswith('REJECTED'):
                    result = line
                    break
        
        # 转换为大写进行比较，提高容错性
        result_upper = result.upper()

        if result_upper.startswith("APPROVED"):
            return ReviewStatus.APPROVED, "剧本审核通过"

        if result_upper.startswith("REJECTED"):
            # 提取反馈信息
            if ":" in result:
                feedback = result.split(":", 1)[1].strip()
            else:
                feedback = "剧本被拒绝，但未提供具体原因"
            return ReviewStatus.REJECTED, feedback

        # 如果响应不符合预期格式，记录详细信息用于调试
        print(f"[DEBUG] 审核器响应格式异常: '{result}' (长度: {len(result)})")
        return ReviewStatus.REJECTED, f"审核结果不明确，需要人工复核。原始响应: {result[:100]}"
