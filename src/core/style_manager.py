"""
风格管理器
统一管理整个视频生成流程的视觉风格决策
"""
from enum import Enum
from typing import Optional
from pydantic import BaseModel


class VisualStyle(str, Enum):
    """视觉风格枚举"""
    PHOTOREALISTIC = "photorealistic"
    ANIME = "anime"
    AUTO = "auto"  # 自动检测


class StyleDecision(BaseModel):
    """风格决策结果"""
    style: VisualStyle
    confidence: float = 1.0
    reason: str = ""
    
    def is_photorealistic(self) -> bool:
        """是否为真实风格"""
        return self.style == VisualStyle.PHOTOREALISTIC
    
    def is_anime(self) -> bool:
        """是否为动漫风格"""
        return self.style == VisualStyle.ANIME


class StyleManager:
    """
    风格管理器
    
    负责在整个视频生成流程中统一管理视觉风格决策：
    1. Stage 1: 剧本生成 - 记录用户风格偏好
    2. Stage 2: 风格决策 - 确定最终风格（Photorealistic / Anime）
    3. Stage 3-5: 应用风格 - 所有后续生成都遵循这个决策
    """
    
    def __init__(self):
        """初始化风格管理器"""
        self._style_decision: Optional[StyleDecision] = None
        self._user_preference: Optional[str] = None
    
    def set_user_preference(self, preference: Optional[str]) -> None:
        """
        设置用户风格偏好
        
        Args:
            preference: 用户输入的风格偏好（可选）
        """
        self._user_preference = preference
        print(f"  📝 用户风格偏好: {preference if preference else '未指定'}")
    
    def make_decision(self, user_preference: Optional[str] = None) -> StyleDecision:
        """
        做出风格决策
        
        Args:
            user_preference: 用户风格偏好（可选）
            
        Returns:
            StyleDecision: 风格决策结果
        """
        if user_preference:
            self._user_preference = user_preference
        
        # 检查用户偏好中是否包含风格关键词
        if self._user_preference:
            preference_lower = self._user_preference.lower()
            
            # 检测动漫风格关键词
            anime_keywords = [
                'anime', 'manga', 'cartoon', 'animated', 
                '动漫', '卡通', '动画', '二次元'
            ]
            if any(keyword in preference_lower for keyword in anime_keywords):
                decision = StyleDecision(
                    style=VisualStyle.ANIME,
                    confidence=0.9,
                    reason=f"用户明确要求动漫风格: '{self._user_preference}'"
                )
                self._style_decision = decision
                print(f"  🎨 风格决策: {decision.style.value} (置信度: {decision.confidence})")
                print(f"     原因: {decision.reason}")
                return decision
            
            # 检测真实风格关键词
            realistic_keywords = [
                'realistic', 'photorealistic', 'cinematic', 'documentary',
                'real', 'photo', 'live-action',
                '真实', '写实', '纪录片', '电影'
            ]
            if any(keyword in preference_lower for keyword in realistic_keywords):
                decision = StyleDecision(
                    style=VisualStyle.PHOTOREALISTIC,
                    confidence=0.9,
                    reason=f"用户明确要求真实风格: '{self._user_preference}'"
                )
                self._style_decision = decision
                print(f"  🎨 风格决策: {decision.style.value} (置信度: {decision.confidence})")
                print(f"     原因: {decision.reason}")
                return decision
        
        # 默认使用真实风格
        decision = StyleDecision(
            style=VisualStyle.PHOTOREALISTIC,
            confidence=0.8,
            reason="默认使用真实摄影风格（用户未明确指定）"
        )
        self._style_decision = decision
        print(f"  🎨 风格决策: {decision.style.value} (置信度: {decision.confidence})")
        print(f"     原因: {decision.reason}")
        return decision
    
    def get_decision(self) -> Optional[StyleDecision]:
        """
        获取当前的风格决策
        
        Returns:
            StyleDecision: 风格决策结果（如果已做出决策）
        """
        return self._style_decision
    
    def get_style_requirements(self) -> dict:
        """
        获取当前风格的具体要求
        
        Returns:
            dict: 包含 requirements 和 forbidden 的字典
        """
        if not self._style_decision:
            # 如果还没有做出决策，先做决策
            self.make_decision()
        
        if self._style_decision.is_photorealistic():
            return {
                "requirements": [
                    "Photorealistic, cinema-quality imagery",
                    "Real-world photography aesthetic",
                    "Natural lighting and authentic materials",
                    "Professional cinematography",
                    "Realistic textures and surfaces"
                ],
                "forbidden": [
                    "Anime, manga, or Japanese animation style",
                    "Cartoon, animated, or illustrated look",
                    "2D, cel-shaded, or flat rendering",
                    "Stylized, semi-realistic, or artistic interpretation",
                    "Thick outlines, comic book style",
                    "Non-photographic rendering"
                ]
            }
        else:  # ANIME
            return {
                "requirements": [
                    "Anime/manga style",
                    "2D illustration quality",
                    "Stylized characteristics",
                    "Consistent anime aesthetic",
                    "Japanese animation style"
                ],
                "forbidden": [
                    "Photorealistic",
                    "Real-world photography",
                    "Live-action style",
                    "3D rendering",
                    "Western cartoon style"
                ]
            }
    
    def get_style_enforcement_text(self) -> str:
        """
        获取风格强制要求的文本（用于提示词）
        
        Returns:
            str: 风格强制要求文本
        """
        if not self._style_decision:
            self.make_decision()
        
        requirements = self.get_style_requirements()
        
        if self._style_decision.is_photorealistic():
            return f"""
⚠️⚠️⚠️ STYLE REQUIREMENT: PHOTOREALISTIC (MANDATORY) ⚠️⚠️⚠️

Decision: {self._style_decision.reason}
Confidence: {self._style_decision.confidence:.1%}

STYLE REQUIREMENTS (MANDATORY):
{chr(10).join(['✓ ' + req for req in requirements['requirements']])}

❌ FORBIDDEN STYLES (DO NOT USE):
{chr(10).join(['❌ ' + forb for forb in requirements['forbidden']])}

This is NON-NEGOTIABLE and applies to ALL generated content.
"""
        else:  # ANIME
            return f"""
⚠️⚠️⚠️ STYLE REQUIREMENT: ANIME/MANGA (MANDATORY) ⚠️⚠️⚠️

Decision: {self._style_decision.reason}
Confidence: {self._style_decision.confidence:.1%}

STYLE REQUIREMENTS (MANDATORY):
{chr(10).join(['✓ ' + req for req in requirements['requirements']])}

❌ FORBIDDEN STYLES (DO NOT USE):
{chr(10).join(['❌ ' + forb for forb in requirements['forbidden']])}

This is NON-NEGOTIABLE and applies to ALL generated content.
"""
    
    def reset(self) -> None:
        """重置风格决策"""
        self._style_decision = None
        self._user_preference = None
        print("  🔄 风格决策已重置")
