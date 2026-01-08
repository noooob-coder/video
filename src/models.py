"""
数据模型定义
"""
from pydantic import BaseModel, Field
from typing import List, Optional
from enum import Enum


class ReviewStatus(str, Enum):
    """审核状态"""
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


# ===========================================
# Stage 1: 概念设计阶段
# ===========================================

class CharacterConcept(BaseModel):
    """角色概念（初步设定）"""
    name: str = Field(..., description="角色名称")
    role: str = Field(..., description="角色定位：主角/反角/配角")
    brief_description: str = Field(..., description="简要描述")
    key_traits: List[str] = Field(default_factory=list, description="关键特质")


class ConceptualDesign(BaseModel):
    """概念设计（Stage1输出）"""
    # 灵感来源
    inspiration_source: str = Field(..., description="灵感来源")
    inspiration_type: str = Field(..., description="灵感类型：个人经历/文学作品/真实事件/新闻/其他")

    # 主题发展
    core_theme: str = Field(..., description="核心主题")
    theme_statement: str = Field(..., description="主题句")
    emotional_goal: str = Field(..., description="希望带给观众的情感和思考")

    # 角色初步设定
    initial_characters: List[CharacterConcept] = Field(default_factory=list, description="初步角色设定")

    # 类型确定
    genre: str = Field(..., description="影片类型：剧情/喜剧/惊悚/科幻/其他")
    tone: str = Field(..., description="基调/风格")
    narrative_style: str = Field(..., description="叙事方式")

    # 目标定位
    target_audience: str = Field(..., description="目标观众")

    # 审核状态
    review_status: ReviewStatus = Field(default=ReviewStatus.PENDING, description="审核状态")
    review_feedback: Optional[str] = Field(default=None, description="审核反馈")


# ===========================================
# Stage 2: 剧本创作阶段
# ===========================================

class CharacterView(BaseModel):
    """角色三视图"""
    character_view_path: Optional[str] = Field(default=None, description="三视图图像路径（包含正面、侧面、背面视图的单张图像）")
    character_description: str = Field(..., description="角色描述")


class MoodBoard(BaseModel):
    """情绪板"""
    color_palette: List[str] = Field(default_factory=list, description="色彩方案")
    style_keywords: List[str] = Field(default_factory=list, description="风格关键词")
    mood_images: List[str] = Field(default_factory=list, description="情绪板图像路径列表")
    visual_style_guide: str = Field(..., description="视觉风格指南文本")
    lighting_style: str = Field(..., description="光影风格描述")
    texture_style: str = Field(..., description="材质纹理风格")

class Script(BaseModel):
    """剧本模型"""
    theme: str = Field(..., description="主题")
    content: str = Field(..., description="剧本内容")
    scenes: List[str] = Field(default_factory=list, description="场景列表")
    has_main_character: bool = Field(default=False, description="是否包含主体角色")
    character_views: Optional[CharacterView] = Field(default=None, description="角色三视图")
    review_status: ReviewStatus = Field(default=ReviewStatus.PENDING, description="审核状态")
    review_feedback: Optional[str] = Field(default=None, description="审核反馈")


class Keyframe(BaseModel):
    """关键帧模型"""
    scene_description: str = Field(..., description="场景描述")
    image_path: Optional[str] = Field(default=None, description="图像路径")
    scene_index: int = Field(..., description="场景索引")


class KeyframeSequence(BaseModel):
    """关键帧序列"""
    script: Script = Field(..., description="关联的剧本")
    mood_board: MoodBoard = Field(..., description="情绪板")
    keyframes: List[Keyframe] = Field(default_factory=list, description="关键帧列表")
    review_status: ReviewStatus = Field(default=ReviewStatus.PENDING, description="���核状态")
    review_feedback: Optional[str] = Field(default=None, description="审核反馈")


class CameraMovement(BaseModel):
    """运镜方式"""
    name: str = Field(..., description="运镜名称")
    prompt: str = Field(..., description="运镜提示词")
    description: str = Field(..., description="运镜描述")
    suitable_scenes: List[str] = Field(default_factory=list, description="适用场景")


class CameraTransition(BaseModel):
    """关键帧间的运镜过渡"""
    from_keyframe_index: int = Field(..., description="起始关键帧索引")
    to_keyframe_index: int = Field(..., description="目标关键帧索引")
    camera_movement: CameraMovement = Field(..., description="运镜方式")
    review_status: ReviewStatus = Field(default=ReviewStatus.PENDING, description="审核状态")
    review_feedback: Optional[str] = Field(default=None, description="审核反馈")


class VideoSegment(BaseModel):
    """视频片段"""
    from_keyframe: Keyframe = Field(..., description="起始关键帧")
    to_keyframe: Keyframe = Field(..., description="目标关键帧")
    camera_transition: CameraTransition = Field(..., description="运镜过渡")
    video_path: Optional[str] = Field(default=None, description="视频路径")
    review_status: ReviewStatus = Field(default=ReviewStatus.PENDING, description="审核状态")
    review_feedback: Optional[str] = Field(default=None, description="审核反馈")


class FinalVideo(BaseModel):
    """最终视频"""
    script: Script = Field(..., description="剧本")
    segments: List[VideoSegment] = Field(default_factory=list, description="视频片段列表")
    final_video_path: Optional[str] = Field(default=None, description="最终视频路径")
