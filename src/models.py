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
