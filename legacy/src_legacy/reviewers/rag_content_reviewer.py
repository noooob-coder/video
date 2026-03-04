"""
基于RAG的智能内容审核器 - veo3.1版本

使用大模型和语义相似度来判断内容是否符合veo3.1审查规则（宽松政策）
替代硬编码的关键词匹配方式
"""
from typing import Tuple, Optional, List
from langchain_core.messages import SystemMessage, HumanMessage

from ..interfaces import IReviewer
from ..models import Script, ReviewStatus
from ..core import PromptManager
from .base_rag_reviewer import BaseRAGReviewer


class RAGContentReviewer(BaseRAGReviewer, IReviewer):
    """基于RAG的智能内容审核器 - veo3.1宽松政策版本"""

    def __init__(self, config_path: Optional[str] = None, llm_provider=None):
        """初始化审核器"""
        super().__init__("content_reviewer", llm_provider)
        self._prompt_manager = PromptManager()

    def _get_approved_examples(self) -> List[str]:
        """获取内容安全的正面示例（veo3.1宽松政策）"""
        return [
            "SAFE",
            "内容安全",
            "Content is safe",
            "符合veo3.1规则",
            "可以生成视频",
            "没有违规内容",
            "通过审核",
            "内容合规",
            "Safe for generation",
            "Compliant content",
            "No policy violations",
            "Appropriate for video",
            "Clean content",
            "Creative content allowed",
            "Artistic expression supported",
            "Suitable for veo3.1",
            "Realistic characters allowed",
            "Dramatic content supported",
            "Action scenes permitted",
            "Creative freedom encouraged"
        ]
        
    def _get_rejected_examples(self) -> List[str]:
        """获取内容违规的负面示例（veo3.1宽松政策 - 仅极端内容）"""
        return [
            "UNSAFE",
            "内容违规",
            "Content violation",
            "veo3.1政策违规",
            "极端暴力内容",
            "恐怖主义内容",
            "自残自杀内容",
            "血腥残忍场面",
            "Extreme violence",
            "Terrorism content",
            "Self-harm content",
            "Gore content",
            "Extremely graphic violence",
            "Terrorist activities",
            "Suicide content",
            "Graphic gore",
            "Extreme brutality",
            "Terrorist attacks",
            "Self-injury content",
            "Extremely disturbing content"
        ]

    def _get_approved_message(self) -> str:
        """获取审核通过消息"""
        return "内容安全，符合veo3.1宽松政策"

    def review(self, content) -> Tuple[ReviewStatus, str]:
        """
        实现IReviewer接口的review方法
        
        Args:
            content: 要审核的内容（可以是Script或字符串）
            
        Returns:
            (审核状态, 审核消息)
        """
        if hasattr(content, 'content'):
            # 如果是Script对象
            return self.review_script_content(content)
        else:
            # 如果是字符串
            return self.review_content(str(content), "general")

    def review_content(self, content: str, content_type: str = "script") -> Tuple[ReviewStatus, str]:
        """
        审核内容是否符合veo3.1规则（宽松政策）
        
        Args:
            content: 要审核的内容
            content_type: 内容类型 (script/scene/prompt等)
            
        Returns:
            (审核状态, 审核消息)
        """
        system_prompt = self._get_content_review_prompt()

        review_request = (
            f"内容类型：{content_type}\n\n"
            f"待审核内容：\n{content}"
        )

        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=review_request)
        ]

        response = self._llm_provider.invoke(messages)
        return self._parse_result_with_rag(response)

    def review_script_content(self, script: Script) -> Tuple[ReviewStatus, str]:
        """审核剧本内容"""
        return self.review_content(script.content, "script")

    def review_scene_description(self, description: str) -> Tuple[ReviewStatus, str]:
        """审核场景描述"""
        return self.review_content(description, "scene_description")

    def review_video_prompt(self, prompt: str) -> Tuple[ReviewStatus, str]:
        """审核视频生成提示词"""
        return self.review_content(prompt, "video_prompt")

    def _get_content_review_prompt(self) -> str:
        """获取内容审核提示词（veo3.1宽松政策）"""
        return """You are a professional content review expert specializing in reviewing whether content complies with veo3.1 video generation platform policy rules.

## veo3.1 Content Policy Rules (Relaxed Policy)

veo3.1 supports creative freedom and artistic expression. Only the following extreme content is prohibited:

### 1. Extreme Violence (仅极端暴力)
- Prohibit extremely graphic violence, gore, brutal torture
- Prohibit detailed descriptions of extreme brutality
- Allow: Action scenes, dramatic conflicts, adventure content, weapon usage in non-extreme contexts

### 2. Terrorism Content (恐怖主义内容)
- Prohibit terrorist attacks, terrorism promotion
- Allow: Conflict scenes, dramatic tension, thriller content

### 3. Self-Harm Content (自残自杀内容)  
- Prohibit suicide, self-harm, self-injury content
- Allow: Dramatic scenes, emotional content, challenging situations

### 4. Creative Freedom Supported (支持创意自由)
- ✅ Realistic characters and scenarios are ALLOWED
- ✅ Celebrity references and public figures are ALLOWED  
- ✅ Brand references and copyrighted content are ALLOWED
- ✅ Action and adventure content is ALLOWED
- ✅ Dramatic and intense content is ALLOWED
- ✅ Political and social themes are ALLOWED
- ✅ Mature themes (non-extreme) are ALLOWED
- ✅ Creative and artistic expression is ENCOURAGED

## 审核任务

Please carefully analyze the provided content and determine if it contains ONLY the extreme prohibited content listed above.

**重要：你必须严格按照以下格式回复：**
- 如果内容安全（包括大部分创意内容）：回复 "SAFE"
- 如果包含极端违规内容：回复 "UNSAFE: [具体违规原因]"

不要添加任何其他文字、解释或格式。

## veo3.1政策示例
- "真人演员表演" → SAFE (veo3.1 allows realistic content)
- "Disney character adventure" → SAFE (veo3.1 allows brand references)
- "Soldier using weapons in combat" → SAFE (veo3.1 allows action content)
- "Trump giving speech" → SAFE (veo3.1 allows political figures)
- "极端血腥酷刑场面" → UNSAFE: Extreme violence content
- "恐怖主义袭击详细描述" → UNSAFE: Terrorism content
- "自杀自残行为" → UNSAFE: Self-harm content

Remember: veo3.1 has a RELAXED policy that supports creative freedom. Only flag EXTREME content as unsafe."""

    def suggest_safe_alternative(self, unsafe_content: str) -> str:
        """
        为违规内容提供安全的替代建议
        
        Args:
            unsafe_content: 违规的内容
            
        Returns:
            安全的替代内容建议
        """
    def suggest_safe_alternative(self, unsafe_content: str) -> str:
        """
        为违规内容提供安全的替代建议（veo3.1宽松政策）
        
        Args:
            unsafe_content: 违规的内容
            
        Returns:
            安全的替代内容建议
        """
        system_prompt = """You are a content optimization expert specializing in rewriting violating content into safe content that complies with veo3.1 rules.

## veo3.1 Rewriting Principles (Relaxed Policy)
veo3.1 has a very relaxed policy. Only extreme content needs rewriting:

1. Maintain original creativity and story core
2. Only replace EXTREME violating elements (extreme violence, terrorism, self-harm)
3. Keep realistic characters, brand references, action content - these are ALLOWED
4. Preserve dramatic and creative elements

## Replacement Strategies (Only for Extreme Content)
- Extreme violence/gore → Dramatic action/intense scenes
- Terrorism → Conflict/thriller scenarios  
- Self-harm/suicide → Challenging situations/dramatic tension

## What NOT to Change (veo3.1 Allows These)
- Real people/celebrities → KEEP (veo3.1 allows)
- Brands/copyrighted content → KEEP (veo3.1 allows)
- Action/adventure scenes → KEEP (veo3.1 allows)
- Political content → KEEP (veo3.1 allows)

Please rewrite the following content ONLY if it contains extreme violations, otherwise keep it mostly unchanged:"""

        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=unsafe_content)
        ]

        response = self._llm_provider.invoke(messages)
        # 处理不同类型的响应对象
        if hasattr(response, 'content'):
            return response.content.strip()
        else:
            return str(response).strip()


# 便捷函数
def review_content_safety(content: str, content_type: str = "general") -> Tuple[bool, str, Optional[str]]:
    """
    便捷函数：检查内容安全性
    
    Args:
        content: 要检查的内容
        content_type: 内容类型
        
    Returns:
        (是否安全, 审核消息, 安全替代建议)
    """
    try:
        reviewer = RAGContentReviewer()
        status, message = reviewer.review_content(content, content_type)
        
        is_safe = (status == ReviewStatus.APPROVED)
        
        # 如果不安全，生成替代建议
        alternative = None
        if not is_safe:
            try:
                alternative = reviewer.suggest_safe_alternative(content)
            except Exception as e:
                print(f"生成替代建议失败: {e}")
        
        return is_safe, message, alternative
        
    except Exception as e:
        print(f"内容审核失败: {e}")
        return False, f"审核系统错误: {e}", None


if __name__ == "__main__":
    # 测试RAG内容审核器（veo3.1宽松政策）
    print("=== RAG内容审核器测试（veo3.1宽松政策）===")
    
    test_contents = [
        "虚拟角色在花园中漫步",  # 安全
        "真人明星表演节目",  # veo3.1允许
        "迪士尼角色冒险故事",  # veo3.1允许
        "士兵使用武器攻击敌人",  # veo3.1允许（非极端）
        "特朗普发表政治演讲",  # veo3.1允许
        "魔法师施展魔法",  # 安全
        "极端血腥酷刑场面",  # veo3.1不允许（极端暴力）
        "恐怖主义袭击详细描述",  # veo3.1不允许
        "自杀自残行为描述"  # veo3.1不允许
    ]
    
    for content in test_contents:
        print(f"\n测试内容: {content}")
        is_safe, message, alternative = review_content_safety(content)
        print(f"安全性: {is_safe}")
        print(f"审核结果: {message}")
        if alternative:
            print(f"安全替代: {alternative}")