"""
数据模型定义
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
# 基础模型定义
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
    shots: List[ShotData] = Field(default_factory=list, description="结构化镜头数据（v3.5 新增）")
    has_main_character: bool = Field(default=False, description="是否包含主体角色")
    character_views: Optional[CharacterView] = Field(default=None, description="角色三视图")
    camera_rig: Optional[CameraRigConfig] = Field(default=None, description="摄影器材配置")
    review_status: ReviewStatus = Field(default=ReviewStatus.PENDING, description="审核状态")
    review_feedback: Optional[str] = Field(default=None, description="审核反馈")
    # 新增字段支持3段式分镜脚本
    script_type: str = Field(default="traditional", description="脚本类型：traditional/storyboard_3_section")
    total_shots: int = Field(default=0, description="总镜头数量")
    sections: List[Dict] = Field(default_factory=list, description="分段信息（仅用于storyboard_3_section类型）")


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
# Stage 2: 分镜生成阶段
# ===========================================

class Storyboard(BaseModel):
    """分镜"""
    scene_index: int = Field(..., description="分镜索引")
    scene_description: str = Field(..., description="分镜描述")
    composition_description: str = Field(..., description="构图描述")
    camera_angle: str = Field(..., description="镜头角度")
    shot_type: str = Field(..., description="景别类型")
    character_action: Optional[str] = Field(default=None, description="角色动作")
    environment_details: Optional[str] = Field(default=None, description="环境细节")


class StoryboardSequence(BaseModel):
    """分镜序列"""
    script: Script = Field(..., description="关联的剧本")
    mood_board: MoodBoard = Field(..., description="情绪板")
    character_views: Optional[CharacterView] = Field(default=None, description="角色三视图")
    storyboards: List[Storyboard] = Field(default_factory=list, description="分镜列表")
    review_status: ReviewStatus = Field(default=ReviewStatus.PENDING, description="审核状态")
    review_feedback: Optional[str] = Field(default=None, description="审核反馈")


# ===========================================
# Stage 3: 关键帧生成阶段
# ===========================================

class Keyframe(BaseModel):
    """关键帧模型"""
    storyboard_index: int = Field(..., description="对应的分镜索引")
    frame_type: str = Field(..., description="帧类型：start_frame/end_frame")
    scene_description: str = Field(..., description="场景描述")
    image_path: Optional[str] = Field(default=None, description="图像路径")


class KeyframeSequence(BaseModel):
    """关键帧序列"""
    storyboard_sequence: StoryboardSequence = Field(..., description="关联的分镜序列")
    keyframes: List[Keyframe] = Field(default_factory=list, description="关键帧列表")
    review_status: ReviewStatus = Field(default=ReviewStatus.PENDING, description="审核状态")
    review_feedback: Optional[str] = Field(default=None, description="审核反馈")


# ===========================================
# Stage 4-5: 运镜和视频生成阶段
# ===========================================

class CameraMovement(BaseModel):
    """运镜方式"""
    name: str = Field(..., description="运镜名称")
    prompt: str = Field(..., description="运镜提示词")
    description: str = Field(..., description="运镜描述")
    suitable_scenes: List[str] = Field(default_factory=list, description="适用场景")


class CameraTransition(BaseModel):
    """关键帧间的运镜过渡"""
    segment_index: int = Field(..., description="分段索引")
    from_keyframe_index: int = Field(..., description="起始关键帧索引")
    to_keyframe_index: int = Field(..., description="目标关键帧索引")
    start_frame: Keyframe = Field(..., description="起始关键帧")
    end_frame: Keyframe = Field(..., description="结束关键帧")
    camera_movement: CameraMovement = Field(..., description="运镜方式")
    review_status: ReviewStatus = Field(default=ReviewStatus.PENDING, description="审核状态")
    review_feedback: Optional[str] = Field(default=None, description="审核反馈")


class GridImage(BaseModel):
    """九宫格图片"""
    grid_index: int = Field(..., description="九宫格索引")
    keyframes: List['Keyframe'] = Field(default_factory=list, description="包含的关键帧列表")
    grid_path: str = Field(..., description="九宫格图片路径")
    keyframe_count: int = Field(..., description="关键帧数量")
    review_status: ReviewStatus = Field(default=ReviewStatus.PENDING, description="审核状态")
    review_feedback: Optional[str] = Field(default=None, description="审核反馈")


class VideoSegment(BaseModel):
    """视频片段"""
    segment_index: int = Field(..., description="分段索引")
    start_frame: Keyframe = Field(..., description="起始关键帧")
    end_frame: Keyframe = Field(..., description="结束关键帧")
    camera_transition: CameraTransition = Field(..., description="运镜过渡")
    video_path: Optional[str] = Field(default=None, description="视频路径")
    review_status: ReviewStatus = Field(default=ReviewStatus.PENDING, description="审核状态")
    review_feedback: Optional[str] = Field(default=None, description="审核反馈")


class FinalVideo(BaseModel):
    """最终视频"""
    script: Script = Field(..., description="剧本")
    segments: List[VideoSegment] = Field(default_factory=list, description="视频片段列表")
    final_video_path: Optional[str] = Field(default=None, description="最终视频路径")
    mood_board: Optional[MoodBoard] = Field(default=None, description="情绪板")
    character_view: Optional[CharacterView] = Field(default=None, description="角色三视图")


# ===========================================
# 剧本分段模型（新增）
# ===========================================

class ScriptSegment(BaseModel):
    """剧本分段 - 将2段式分镜脚本按原有结构分段"""
    segment_index: int = Field(..., description="分段索引（0, 1）")
    section_name: str = Field(..., description="分段名称（如：Section 1 - The Conflict/Build-up）")
    shots: List = Field(default_factory=list, description="该分段包含的镜头列表")
    shot_count: int = Field(..., description="镜头数量")
    content_summary: str = Field(..., description="内容摘要")
    detailed_description: str = Field(..., description="详细描述")
    key_elements: List[str] = Field(default_factory=list, description="关键元素")
    emotional_tone: str = Field(default="cinematic", description="情感基调")
    original_script_theme: str = Field(..., description="原始剧本主题")


# ===========================================
# 内容分段模型（新增）
# ===========================================

class ContentSegment(BaseModel):
    """内容分段 - 将剧本按内容逻辑分成多个片段"""
    segment_index: int = Field(..., description="分段索引（0, 1, 2...）")
    start_time: float = Field(..., description="开始时间（秒）")
    end_time: float = Field(..., description="结束时间（秒）")
    duration: float = Field(..., description="时长（秒）")
    content_summary: str = Field(..., description="内容摘要")
    detailed_description: str = Field(..., description="详细描述")
    key_elements: List[str] = Field(default_factory=list, description="关键元素")
    emotional_tone: str = Field(default="neutral", description="情感基调")
    transition_hint: Optional[str] = Field(default=None, description="与下一段的过渡提示")


class SegmentedScript(BaseModel):
    """分段后的剧本"""
    original_script: Script = Field(..., description="原始剧本")
    segments: List[ContentSegment] = Field(default_factory=list, description="内容分段列表")
    total_duration: float = Field(default=45.0, description="总时长（秒）")
    segment_count: int = Field(default=3, description="分段数量")


class SegmentStoryboard(BaseModel):
    """分段分镜 - 每个内容分段对应的分镜序列"""
    segment_index: int = Field(..., description="对应的内容分段索引")
    content_segment: ContentSegment = Field(..., description="对应的内容分段")
    storyboards: List[Storyboard] = Field(default_factory=list, description="该分段的分镜列表")
    # 移除固定的target_keyframe_count，改为动态生成


class SegmentKeyframes(BaseModel):
    """分段关键帧 - 每个内容分段对应的链式关键帧"""
    segment_index: int = Field(..., description="对应的内容分段索引")
    keyframes: List[Keyframe] = Field(default_factory=list, description="该分段的链式关键帧列表（每个分镜一张）")
    grid_image: Optional[GridImage] = Field(default=None, description="对应的动态网格图像")
