"""
数据模型定义 - Hero Frame Pipeline
"""
from pydantic import BaseModel, Field
from typing import List, Optional, Dict
from enum import Enum


class ReviewStatus(str, Enum):
    """审核状态"""
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


# ===========================================
# Hero Frame Pipeline 核心模型
# ===========================================

class FullScript(BaseModel):
    """完整剧本（Stage 1a）"""
    theme: str = Field(..., description="主题")
    visual_style: Optional[str] = Field(default=None, description="视觉风格")
    content: str = Field(..., description="完整剧本内容（prose格式）")


class CharacterView(BaseModel):
    """角色三视图"""
    character_view_path: Optional[str] = Field(default=None, description="三视图图像路径（包含正面、侧面、背面视图的单张图像）")
    character_description: str = Field(..., description="角色描述")
    is_anime_style: bool = Field(default=False, description="是否为动漫风格（由GPT判断）")
    style_analysis: Optional[str] = Field(default=None, description="风格分析说明")


class MoodBoard(BaseModel):
    """情绪板"""
    color_palette: List[str] = Field(default_factory=list, description="色彩方案")
    style_keywords: List[str] = Field(default_factory=list, description="风格关键词")
    mood_images: List[str] = Field(default_factory=list, description="情绪板图像路径列表")
    visual_style_guide: str = Field(..., description="视觉风格指南文本")
    lighting_style: str = Field(..., description="光影风格描述")
    texture_style: str = Field(..., description="材质纹理风格")
    mood_board_path: Optional[str] = Field(default=None, description="主要情绪板图片路径（用作参考图片）")


class CameraRigConfig(BaseModel):
    """摄影器材配置"""
    rig_type: str = Field(..., description="器材类型")
    name: str = Field(..., description="器材名称")
    camera: str = Field(..., description="摄影机型号")
    lens: List[str] = Field(default_factory=list, description="镜头列表")
    film_stock: Optional[str] = Field(default=None, description="胶片类型")
    shutter: Optional[str] = Field(default=None, description="快门类型")
    texture: Optional[List[str]] = Field(default=None, description="质感效果")
    aspect_ratio: str = Field(..., description="画幅比例")
    description: str = Field(..., description="器材描述")
    focal_length: Optional[str] = Field(default=None, description="焦距")
    aperture: Optional[str] = Field(default=None, description="光圈")


class ShotData(BaseModel):
    """结构化镜头数据 - v3.6 Subject & Environment First + Optical Rig + Reference Anchor"""
    shot_number: int = Field(..., description="镜头编号")
    subject: str = Field(..., description="主体定义（类型、状态、位置、外观）")
    environment: str = Field(..., description="环境定义（位置类型、名称、氛围、细节、演变）")
    subject_environment_relationship: str = Field(..., description="主体-环境关系（空间、尺度、交互、连贯性）")
    duration: int = Field(..., description="镜头时长（秒）：4、6 或 8")
    optical_rig: str = Field(..., description="虚拟器材配置（Camera Body, Lens Class, Focal Length, Aperture）")
    tri_axis_movement: str = Field(..., description="三轴运动（Z轴+X轴+Y轴）")
    narrative_intent: str = Field(..., description="叙事意图（Character Follow, Emotional Intensify 等）")
    visual_description: str = Field(..., description="视觉描述（三层景深结构：Foreground/Middle Ground/Background）")
    start_frame_intention: str = Field(..., description="Start Frame Intention (subject state, environment state, focus, composition, depth of field)")
    end_frame_intention: str = Field(..., description="结束帧意图（主体状态、环境状态、焦点、构图、景深）")
    reference_anchor: str = Field(..., description="一致性锚点（仅用于视频生成，如 'Lock Target: Subject face using SoulID'）")
    sound_design: str = Field(..., description="音效设计")
    director_note: str = Field(..., description="导演备注")


class Script(BaseModel):
    """剧本模型"""
    theme: str = Field(..., description="主题")
    style: Optional[str] = Field(default="", description="风格")
    visual_style: Optional[str] = Field(default="", description="视觉风格（用户指定的风格）")
    content: str = Field(..., description="剧本内容（45秒左右，连贯叙述）")
    scenes: List[str] = Field(default_factory=list, description="解析出的场景列表")
    shots: List[ShotData] = Field(default_factory=list, description="结构化镜头数据")
    has_main_character: bool = Field(default=False, description="是否包含主体角色")
    character_views: Optional[CharacterView] = Field(default=None, description="角色三视图")
    camera_rig: Optional[CameraRigConfig] = Field(default=None, description="摄影器材配置")
    review_status: ReviewStatus = Field(default=ReviewStatus.PENDING, description="审核状态")
    review_feedback: Optional[str] = Field(default=None, description="审核反馈")
    script_type: str = Field(default="traditional", description="脚本类型")
    total_shots: int = Field(default=0, description="总镜头数量")
    sections: List[Dict] = Field(default_factory=list, description="分段信息")


class FinalVideo(BaseModel):
    """最终视频"""
    script: Script = Field(..., description="剧本")
    final_video_path: Optional[str] = Field(default=None, description="最终视频路径")
    mood_board: Optional[MoodBoard] = Field(default=None, description="情绪板")
    character_view: Optional[CharacterView] = Field(default=None, description="角色三视图")


# ===========================================
# 旧工作流模型（保留用于兼容性）
# ===========================================

class CharacterConcept(BaseModel):
    """角色概念（初步设定）- Stage 1 使用"""
    name: str = Field(..., description="角色名称")
    role: str = Field(..., description="角色定位：主角/反角/配角")
    brief_description: str = Field(..., description="简要描述")
    key_traits: List[str] = Field(default_factory=list, description="关键特质")


class ConceptualDesign(BaseModel):
    """概念设计（Stage1输出）- 旧工作流使用"""
    inspiration_source: str = Field(..., description="灵感来源")
    inspiration_type: str = Field(..., description="灵感类型：个人经历/文学作品/真实事件/新闻/其他")
    core_theme: str = Field(..., description="核心主题")
    theme_statement: str = Field(..., description="主题句")
    emotional_goal: str = Field(..., description="希望带给观众的情感和思考")
    initial_characters: List[CharacterConcept] = Field(default_factory=list, description="初步角色设定")
    genre: str = Field(..., description="影片类型：剧情/喜剧/惊悚/科幻/其他")
    tone: str = Field(..., description="基调/风格")
    narrative_style: str = Field(..., description="叙事方式")
    target_audience: str = Field(..., description="目标观众")
    review_status: ReviewStatus = Field(default=ReviewStatus.PENDING, description="审核状态")
    review_feedback: Optional[str] = Field(default=None, description="审核反馈")
