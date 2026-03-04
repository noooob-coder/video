"""
数据模型定义 - Hero Frame Pipeline v6.3
场景优先架构：剧本生成阶段定义场景，节拍拆解分配 scene_id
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

# v7.5 新增：智能背景元素系统
class ElementImportance(str, Enum):
    """元素重要性级别（v7.5）"""
    CRITICAL = "critical"    # 定义场景身份的元素（如剧场观众）
    HIGH = "high"           # 视觉上突出的元素
    MEDIUM = "medium"       # 增加氛围的元素
    LOW = "low"            # 次要细节


class ConsistencyLevel(str, Enum):
    """一致性要求级别（v7.5）"""
    MUST_MATCH = "must-match"      # 必须完全一致（数量、位置、状态）
    SHOULD_MATCH = "should-match"  # 应该一致（允许 ±10% 变化）
    CAN_VARY = "can-vary"          # 可以变化（如移动的人群）


class ElementState(str, Enum):
    """元素状态类型（v7.5）"""
    STATIC = "static"      # 静态不变
    DYNAMIC = "dynamic"    # 动态变化（需要追踪状态）
    EVOLVING = "evolving"  # 渐进演化（如光线变化）


class BackgroundElement(BaseModel):
    """智能背景元素定义（v7.5）"""
    element_id: str = Field(..., description="元素唯一ID（如 'audience_001', 'hologram_001'）")
    category: str = Field(..., description="元素类别（自动生成，不限于预定义类别）")
    description: str = Field(..., description="详细描述（数量 + 外观 + 状态）")

    # 智能评估字段
    importance: ElementImportance = Field(..., description="重要性级别（自动评估）")
    consistency: ConsistencyLevel = Field(..., description="一致性要求（自动确定）")
    state_type: ElementState = Field(default=ElementState.STATIC, description="状态类型")

    # 状态追踪（用于动态元素）
    state_changes: Optional[Dict[str, str]] = Field(
        default=None,
        description="状态变化映射 {shot_id: state_description}"
    )

    # 推理过程
    reasoning: str = Field(..., description="为什么这个元素重要？为什么需要这个一致性级别？")

    # 位置信息（可选）
    spatial_info: Optional[str] = Field(default=None, description="位置描述（如 'background left', 'foreground center'）")


class SceneDefinition(BaseModel):
    """场景定义（v6.3 新增，v7.5 智能增强）- 在剧本生成阶段定义"""
    scene_id: str = Field(..., description="场景ID（如 'scene_a', 'scene_b'）")
    scene_name: str = Field(..., description="场景名称（如 '剧院后台', '舞台中央'）")
    location_type: str = Field(..., description="场所类型（如 'backstage', 'stage', 'street'）")
    description: str = Field(..., description="场景详细描述")
    atmosphere: str = Field(default="", description="氛围描述")
    lighting: str = Field(default="", description="光照描述")

    # v7.5 新增：智能背景元素系统
    background_elements: List['BackgroundElement'] = Field(
        default_factory=list,
        description="智能分析生成的背景元素列表"
    )

    # v7.5 新增：场景分析元数据
    scene_identity: str = Field(default="", description="场景的核心身份（如 'theater performance', 'sci-fi lab'）")
    narrative_role: str = Field(default="", description="场景在叙事中的作用")

    # 向后兼容字段（deprecated）
    key_elements: List[str] = Field(default_factory=list, description="[Deprecated v7.5] 使用 background_elements 代替")
    background_people: str = Field(default="NONE", description="[Deprecated v7.5] 使用 background_elements 代替")

    def has_background_elements(self) -> bool:
        """检查是否有背景元素（v7.5）"""
        return len(self.background_elements) > 0

    def get_critical_elements(self) -> List['BackgroundElement']:
        """获取所有 CRITICAL 重要性的元素（v7.5）"""
        return [e for e in self.background_elements if e.importance == ElementImportance.CRITICAL]

    def get_background_summary(self) -> str:
        """获取背景元素摘要（用于日志输出）（v7.5）"""
        if not self.background_elements:
            return "NONE"

        summary_parts = []
        for elem in self.background_elements:
            summary_parts.append(f"[{elem.importance.value}] {elem.category}: {elem.description[:50]}...")

        return "\n      ".join(summary_parts)


class CharacterDefinition(BaseModel):
    """角色定义（v7.0 新增）- 在剧本生成阶段定义，支持多角色
    v7.2 新增：detailed_description 用于视频生成时的角色一致性
    """
    character_id: str = Field(..., description="角色ID（如 'char_a', 'char_b'）")
    name: str = Field(..., description="角色名称")
    role: str = Field(default="main", description="角色类型：main（主角）, supporting（配角）, background（背景角色）")
    gender: str = Field(default="", description="性别")
    age: str = Field(default="", description="年龄或年龄段")
    ethnicity: str = Field(default="", description="种族/民族（如 East Asian, Caucasian, African 等）")
    appearance: str = Field(..., description="外貌描述（身高、体型、发型、发色、肤色等）")
    clothing: str = Field(default="", description="服装描述")
    distinctive_features: List[str] = Field(default_factory=list, description="显著特征（疤痕、纹身、配饰等）")
    personality_traits: List[str] = Field(default_factory=list, description="性格特点（用于表情/姿态参考）")
    # v7.10: 群体角色标记（由 LLM 在生成时标记，群体角色不生成四视图）
    is_group: bool = Field(default=False, description="是否为群体角色（观众、路人、人群等），群体角色不生成四视图")
    # 四视图相关
    four_view_path: Optional[str] = Field(default=None, description="该角色的四视图路径")
    # v7.2 新增：详细文字描述（用于视频生成时的角色一致性）
    detailed_description: str = Field(default="", description="详细的角色文字描述（用于视频生成 prompt）")

    def get_video_prompt_description(self) -> str:
        """获取用于视频生成的角色描述"""
        if self.detailed_description:
            return self.detailed_description
        # 如果没有详细描述，从其他字段组合
        parts = []
        if self.ethnicity:
            parts.append(self.ethnicity)
        if self.gender:
            parts.append(self.gender)
        if self.age:
            parts.append(f"({self.age})")
        if self.appearance:
            parts.append(self.appearance)
        if self.clothing:
            parts.append(f"wearing {self.clothing}")
        if self.distinctive_features:
            parts.append(f"with {', '.join(self.distinctive_features)}")
        return " ".join(parts) if parts else self.name


class MultiCharacterFourView(BaseModel):
    """多角色四视图参考（v7.7.4 独立四视图）- 每个角色的四视图保持独立"""
    combined_four_view_path: Optional[str] = Field(default=None, description="[Deprecated v7.7.4] 不再生成合并图")
    characters: List[CharacterDefinition] = Field(default_factory=list, description="角色定义列表")
    individual_four_views: Dict[str, str] = Field(default_factory=dict, description="各角色单独的四视图路径 {character_id: path}")

    def get_character_by_id(self, character_id: str) -> Optional[CharacterDefinition]:
        """根据ID获取角色定义"""
        for char in self.characters:
            if char.character_id == character_id:
                return char
        return None

    def get_four_view_path(self, character_id: str) -> Optional[str]:
        """获取指定角色的四视图路径"""
        return self.individual_four_views.get(character_id)


class FullScript(BaseModel):
    """完整剧本（Stage 1a）- v7.0 增加角色定义"""
    theme: str = Field(..., description="主题")
    visual_style: Optional[str] = Field(default=None, description="视觉风格")
    content: str = Field(..., description="完整剧本内容（prose格式）")
    # v6.3 新增：场景定义列表
    scene_definitions: List[SceneDefinition] = Field(default_factory=list, description="场景定义列表（在剧本生成阶段确定）")
    # v7.0 新增：角色定义列表
    character_definitions: List[CharacterDefinition] = Field(default_factory=list, description="角色定义列表（在剧本生成阶段确定）")


class CharacterView(BaseModel):
    """角色三视图（保留用于兼容性）"""
    character_view_path: Optional[str] = Field(default=None, description="三视图图像路径（包含正面、侧面、背面视图的单张图像）")
    character_description: str = Field(..., description="角色描述")
    is_anime_style: bool = Field(default=False, description="是否为动漫风格（由GPT判断）")
    style_analysis: Optional[str] = Field(default=None, description="风格分析说明")


class FourView(BaseModel):
    """四视图参考（v6.0 新增）- 正面+左侧+右侧+背面
    v7.2 新增：detailed_description 用于视频生成时的角色一致性
    """
    four_view_path: Optional[str] = Field(default=None, description="四视图图像路径（包含正面、左侧、右侧、背面视图的单张图像）")
    subject_description: str = Field(..., description="主体描述")
    is_anime_style: bool = Field(default=False, description="是否为动漫风格")
    style_analysis: Optional[str] = Field(default=None, description="风格分析说明")
    # v7.2 新增：详细文字描述（用于视频生成时的角色一致性）
    detailed_description: str = Field(default="", description="详细的主体文字描述（用于视频生成 prompt，包含种族、外貌、服装等）")

    def get_video_prompt_description(self) -> str:
        """获取用于视频生成的主体描述"""
        if self.detailed_description:
            return self.detailed_description
        return self.subject_description


class MoodBoard(BaseModel):
    """情绪板（保留用于兼容性）"""
    color_palette: List[str] = Field(default_factory=list, description="色彩方案")
    style_keywords: List[str] = Field(default_factory=list, description="风格关键词")
    mood_images: List[str] = Field(default_factory=list, description="情绪板图像路径列表")
    visual_style_guide: str = Field(..., description="视觉风格指南文本")
    lighting_style: str = Field(..., description="光影风格描述")
    texture_style: str = Field(..., description="材质纹理风格")
    mood_board_path: Optional[str] = Field(default=None, description="主要情绪板图片路径（用作参考图片）")


class SceneReference(BaseModel):
    """场景参考（v6.0 新增）- 纯背景，无主体"""
    scene_image_path: Optional[str] = Field(default=None, description="场景参考图路径（纯背景，无主体）- 兼容旧版单场景")
    # v6.2 新增：多场景支持
    image_path: Optional[str] = Field(default=None, description="场景参考图路径（别名，兼容性）")
    scene_id: str = Field(default="", description="场景ID（用于多场景映射）")
    scene_name: str = Field(default="", description="场景名称")
    color_palette: List[str] = Field(default_factory=list, description="色彩方案")
    style_keywords: List[str] = Field(default_factory=list, description="风格关键词")
    visual_style_guide: str = Field(default="", description="视觉风格指南")
    lighting_style: str = Field(default="", description="光影风格")
    lighting_direction: str = Field(default="top-left", description="光源方向（用于主体帧合成一致性）")
    texture_style: str = Field(default="", description="材质纹理风格")
    environment_description: str = Field(default="", description="环境描述")
    atmosphere: str = Field(default="", description="氛围描述")
    # v7.3 新增：背景人物设定
    background_people: str = Field(default="NONE", description="背景人物设定（NONE 表示无背景人物）")
    # v7.3 新增：关键元素/道具
    key_elements: List[str] = Field(default_factory=list, description="关键元素/道具列表")


class MultiSceneReference(BaseModel):
    """多场景参考（v6.2 新增）- 支持多个场景"""
    scenes: List[SceneReference] = Field(default_factory=list, description="场景参考列表")
    shot_scene_mapping: Dict[int, str] = Field(default_factory=dict, description="镜头到场景ID的映射 {shot_index: scene_id}")

    def get_scene_for_shot(self, shot_index: int) -> Optional[SceneReference]:
        """获取指定镜头对应的场景参考"""
        scene_id = self.shot_scene_mapping.get(shot_index)
        if scene_id:
            for scene in self.scenes:
                if scene.scene_id == scene_id:
                    return scene
        # 如果没有映射，返回第一个场景作为默认
        return self.scenes[0] if self.scenes else None

    def get_scene_by_id(self, scene_id: str) -> Optional[SceneReference]:
        """根据 scene_id 获取场景参考（v7.3 新增）"""
        for scene in self.scenes:
            if scene.scene_id == scene_id:
                return scene
        return None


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
    """结构化镜头数据 - v7.7 简化优化版

    移除字段：
    - sound_design: 完全未使用，音频由Doubao自动生成
    - camera_start_offset: 反摆拍系统，实际效果未验证
    - movement_rhythm: 反摆拍系统，实际效果未验证
    - subject_camera_sync: 反摆拍系统，实际效果未验证
    - shot_type: 原用途已被v7.3.4废弃（强制所有镜头使用end frame）
    """
    # 核心字段
    shot_number: int = Field(..., description="镜头编号")
    scene_id: str = Field(default="", description="场景ID（对应 SceneDefinition.scene_id）")
    subject: str = Field(..., description="主体定义（类型、状态、位置、外观）")
    environment: str = Field(..., description="环境定义（位置类型、名称、氛围、细节、演变）")
    subject_environment_relationship: str = Field(..., description="主体-环境关系（空间、尺度、交互、连贯性）")
    duration: int = Field(..., description="镜头时长（秒）：4-12 秒范围内的整数，由LLM根据内容节奏决定")

    # 摄影参数
    optical_rig: str = Field(..., description="虚拟器材配置（Camera Body, Lens Class, Focal Length, Aperture）")
    tri_axis_movement: str = Field(..., description="三轴运动（Z轴+X轴+Y轴）")
    narrative_intent: str = Field(..., description="叙事意图（Character Follow, Emotional Intensify 等）")

    # 视觉描述
    visual_description: str = Field(..., description="视觉描述（三层景深结构：Foreground/Middle Ground/Background）")
    start_frame_intention: str = Field(..., description="起始帧意图（整体画面状态）")
    end_frame_intention: str = Field(..., description="结束帧意图（整体画面状态）")

    # 主体动作
    start_subject_action: str = Field(default="", description="起始帧主体动作（主体姿态+动作状态）")
    end_subject_action: str = Field(default="", description="结束帧主体动作（主体姿态+动作状态）")

    # v7.12 新增：分镜细节字段
    # v7.13: 新增 foreground, midground, background 三层景深字段
    shot_size: str = Field(default="", description="景别")
    camera_angle: str = Field(default="", description="视角")
    subject_pose: str = Field(default="", description="主体姿态")
    subject_position: str = Field(default="", description="主体位置")
    subject_state: str = Field(default="", description="主体状态（人：表情，动物：神态，物体：状态）")
    appendage_state: str = Field(default="", description="末端状态（人手/动物肢体/机械臂等的位置和动作）")
    lighting_detail: str = Field(default="", description="光影细节")
    atmosphere: str = Field(default="", description="氛围描述")
    background_detail: str = Field(default="", description="背景细节")
    foreground: str = Field(default="", description="前景细节（靠近镜头的元素）")
    midground: str = Field(default="", description="中景细节（主体周围的元素）")
    background: str = Field(default="", description="背景细节（远处的环境元素）")
    prop_state: str = Field(default="", description="道具状态")
    composition_hint: str = Field(default="", description="构图提示")

    # 一致性控制
    reference_anchor: str = Field(..., description="一致性锚点（仅用于视频生成，如 'Lock Target: Subject face using SoulID'）")
    use_end_frame: bool = Field(default=True, description="是否使用尾帧约束（v7.3.4强制为True）")
    transition_description: str = Field(default="", description="首尾帧过渡描述（4-12秒内可完成的变化）")

    # 多角色支持
    characters_in_shot: List[str] = Field(default_factory=list, description="该镜头中出现的角色ID列表（如 ['char_a', 'char_b']），用于智能选择参考图")
    has_subject_in_shot: bool = Field(default=True, description="该镜头是否有明确主体")

    # 导演备注
    director_note: str = Field(default="", description="导演备注")


class FrameShotData(BaseModel):
    """分镜帧剧本 (v7.12 新增) - 用于生成高质量分镜图（首帧）"""
    shot_number: int = Field(..., description="镜头编号")
    scene_id: str = Field(default="", description="场景ID")
    subject: str = Field(..., description="主体定义")
    environment: str = Field(..., description="环境定义")
    visual_description: str = Field(..., description="视觉描述")
    optical_rig: str = Field(..., description="虚拟器材配置")
    start_frame_intention: str = Field(..., description="起始帧意图")
    start_subject_action: str = Field(default="", description="起始帧主体动作")
    shot_size: str = Field(default="", description="景别")
    camera_angle: str = Field(default="", description="视角")
    subject_pose: str = Field(default="", description="主体姿态")
    subject_position: str = Field(default="", description="主体位置")
    subject_state: str = Field(default="", description="主体状态（人：表情，动物：神态，物体：状态）")
    appendage_state: str = Field(default="", description="末端状态（人手/动物肢体/机械臂等）")
    lighting_detail: str = Field(default="", description="光影细节")
    atmosphere: str = Field(default="", description="氛围描述")
    background_detail: str = Field(default="", description="背景细节")
    # v7.13: 新增三层景深字段
    foreground: str = Field(default="", description="前景细节（靠近镜头的元素）")
    midground: str = Field(default="", description="中景细节（主体周围的元素）")
    background: str = Field(default="", description="背景细节（远处的环境元素）")
    prop_state: str = Field(default="", description="道具状态")
    composition_hint: str = Field(default="", description="构图提示")
    characters_in_shot: List[str] = Field(default_factory=list, description="角色ID列表")
    has_subject_in_shot: bool = Field(default=True, description="是否有明确主体")


class VideoShotData(BaseModel):
    """视频剧本 (v7.12 新增，v7.14 精简版) - 用于生成视频片段

    精简说明：
    - 移除 subject_environment_relationship：已合并到 visual_description
    - 移除 narrative_intent：视频模型不理解元信息
    - 移除 reference_anchor：视频模型不需要文字锚点
    - 核心原则：视频模型更依赖首尾帧图像而非文字描述
    """
    shot_number: int = Field(..., description="镜头编号")
    scene_id: str = Field(default="", description="场景ID（用于场景映射）")
    duration: int = Field(..., description="镜头时长（秒）")
    subject: str = Field(default="", description="主体定义")
    environment: str = Field(default="", description="环境定义")
    visual_description: str = Field(default="", description="视觉描述（优先使用）")
    start_subject_action: str = Field(default="", description="起始帧动作描述")
    end_subject_action: str = Field(default="", description="结束帧动作描述")
    tri_axis_movement: str = Field(default="", description="三轴运动")


class Script(BaseModel):
    """剧本模型 - v7.12 分离架构"""
    theme: str = Field(..., description="主题")
    style: Optional[str] = Field(default="", description="风格")
    visual_style: Optional[str] = Field(default="", description="视觉风格")
    content: str = Field(..., description="剧本内容")
    scene_definitions: List[SceneDefinition] = Field(default_factory=list, description="场景定义列表")
    character_definitions: List[CharacterDefinition] = Field(default_factory=list, description="角色定义列表")
    scenes: List[str] = Field(default_factory=list, description="场景列表")
    frame_shots: List[FrameShotData] = Field(default_factory=list, description="分镜帧剧本列表")
    video_shots: List[VideoShotData] = Field(default_factory=list, description="视频剧本列表")
    shots: List[ShotData] = Field(default_factory=list, description="[Deprecated] 结构化镜头数据")
    has_main_character: bool = Field(default=False, description="是否包含主体角色")
    character_views: Optional[CharacterView] = Field(default=None, description="角色三视图")
    four_view: Optional[FourView] = Field(default=None, description="四视图参考")
    multi_character_four_view: Optional[MultiCharacterFourView] = Field(default=None, description="多角色四视图参考")
    camera_rig: Optional[CameraRigConfig] = Field(default=None, description="摄影器材配置")
    review_status: ReviewStatus = Field(default=ReviewStatus.PENDING, description="审核状态")
    review_feedback: Optional[str] = Field(default=None, description="审核反馈")
    script_type: str = Field(default="traditional", description="脚本类型")
    total_shots: int = Field(default=0, description="总镜头数量（v7.1: 动态计算，不再固定为9）")
    sections: List[Dict] = Field(default_factory=list, description="分段信息")

    def get_shot_count(self) -> int:
        """获取实际镜头数量（v7.12 优先使用 frame_shots）"""
        if self.frame_shots:
            return len(self.frame_shots)
        if self.video_shots:
            return len(self.video_shots)
        if self.shots:
            return len(self.shots)
        return self.total_shots


class FinalVideo(BaseModel):
    """最终视频"""
    script: Script = Field(..., description="剧本")
    final_video_path: Optional[str] = Field(default=None, description="最终视频路径")
    mood_board: Optional[MoodBoard] = Field(default=None, description="情绪板（兼容性）")
    scene_reference: Optional[SceneReference] = Field(default=None, description="场景参考（v6.0 兼容）")
    multi_scene_reference: Optional[MultiSceneReference] = Field(default=None, description="多场景参考（v6.2）")
    character_view: Optional[CharacterView] = Field(default=None, description="角色三视图（兼容性）")
    four_view: Optional[FourView] = Field(default=None, description="四视图参考（v6.0）")
    session_id: Optional[str] = Field(default=None, description="会话ID（用于文件命名一致性）")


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
