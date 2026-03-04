"""
完整帧生成器 (v7.9)
直接生成包含主体+背景的完整首帧
根据 use_end_frame 字段智能决定是否生成尾帧
使用四视图和多场景参考确保一致性
每个镜头匹配对应的场景参考图

v7.9 改进（Prompt 精简）：
- 提示词从 280-400 词精简到 60-80 词
- 移除 Style/HANDS/COMPOSITION 三大否定约束块（~80 词）
- 所有约束改为正面描述语言（图像模型对正面指令响应更好）
- 景别指令精简（去掉冗余解释）
- 排除指令精简（正面场景描述替代否定约束）
- 参考图指导精简（一句话）
- 质量控制交由 FrameVerifier 5 项检查兜底

v7.8.3 改进（非角色镜头优化）：
- 非角色镜头（观众、乐器细节等）使用纯文生图，不传任何参考图
- 角色名清洗：从 prompt 中移除角色名，替换为通用描述
- 强化排除指令：CRITICAL CONSTRAINT 确保不出现主角
- 修复 transition_line 在 sanitization 之前构建的 bug
- 修复候选帧方法中 scene reference 缺少 is_char_shot 门控

v7.7.5 改进（精简图像 Prompt）：
- 精简 prompt：从 300-500 词缩减到 60-100 词
- 去掉图像模型不需要的字段：tri_axis、narrative_intent、camera_offset
- 合并冗余字段：relationship → visual_desc, frame_intention → subject_action
- optical_rig 转换为视觉效果描述（图像模型不理解设备型号）
- 精简风格约束（从30行缩减到2句）
- 精简参考图约束（参考图已作为 image input 传入）
- 修复 _generate_end_frame 中 _select_reference_images_for_shot 缺少 shot_index 的 bug
- 修复候选帧方法中 combined_four_view_path 的过时引用

v7.5.2.2 改进：
- 智能参考图选择：根据 characters_in_shot 字段智能选择 1-3 张参考图
- 多角色优化：单角色镜头使用单个角色四视图，多角色镜头使用多个角色四视图
- 零成本提升：充分利用 qwen-image-edit-max 的多图参考能力（1-3 张）

v7.5.2 改进：
- 状态追踪系统：追踪角色、对象、场景状态，验证连续性
- 物理约束验证：确保状态变化符合物理规律

v7.3 改进：
- 智能首尾帧控制：根据 shot.use_end_frame 决定是否生成尾帧
- 返回类型改为 List[Tuple[str, Optional[str]]]（首帧路径，可选尾帧路径）
- 使用 transition_description 生成尾帧

v7.1 改进：
- 移除尾帧生成（use_end_frame_constraint 已废弃）
- 返回类型从 List[Tuple[str, str]] 改为 List[str]
- 支持动态分镜数量
"""
from typing import Optional, List, Union, Tuple
import os
import re
import yaml
from pathlib import Path
from datetime import datetime

from ..models import Script, ShotData, FourView, SceneReference, MultiSceneReference, MultiCharacterFourView
from ..core import PromptManager, ImageGenerator
from ..interfaces import IGenerator
from ..utils import StateTracker  # v7.5.2: 状态追踪系统
from ..utils.crowd_detection import (  # v7.10: 群体检测共享模块
    is_crowd_character,
    # v7.10.3: 移除 normalize_group_direction 导入（不再使用）
    CROWD_ENVIRONMENT_KEYWORDS,
    NON_CHARACTER_PATTERNS,
    AUDIENCE_SHOT_PATTERNS,
    INSTRUMENT_DETAIL_PATTERNS,
)
from .frame_verifier import FrameVerifier, VerificationResult  # v7.8.2: 帧验证器
from .action_rewriter import ActionRewriter  # v7.10: 动作→视觉状态重写器


class CompleteFrameGenerator(IGenerator):
    """完整帧生成器 - 直接生成主体+背景的完整帧（v7.5.2 状态追踪模式）"""

    # v7.10: 人群关键词映射 — 使用共享模块 crowd_detection.CROWD_ENVIRONMENT_KEYWORDS
    _CROWD_KEYWORDS = CROWD_ENVIRONMENT_KEYWORDS

    # Prompt 模板常量（避免散落在方法中的硬编码字符串）
    # v7.10.3: 强化 16:9 比例约束，确保所有生成图片比例一致
    _PROMPT_PREFIX = "Photorealistic cinematic photograph. CRITICAL: Output image MUST be exactly 16:9 aspect ratio (widescreen). Single continuous frame."
    _PROMPT_PREFIX_END = "Photorealistic cinematic photograph (end frame). CRITICAL: Output image MUST be exactly 16:9 aspect ratio (widescreen). Single continuous frame."
    _END_FRAME_CONSISTENCY = "Same environment, lighting, and colors as start frame. Only pose and position change."
    _FACING_KEYWORDS = ['facing', 'toward', 'looking at', 'turned to']

    # 焦距/光圈阈值（用于 _extract_framing_instruction 和 _convert_optical_rig_to_effect）
    _FOCAL_DEFAULT = 50
    _FOCAL_MACRO_MIN = 50       # >= 此值 + macro/close-up 关键词 → 极近景
    _FOCAL_WIDE_MAX = 35        # <= 此值 + wide 关键词 → 广角全景
    _FOCAL_TELEPHOTO_MIN = 100  # >= 此值 → 长焦压缩
    _FOCAL_MEDIUM_RANGE = (35, 85)  # 中景焦距范围
    _FOCAL_WIDE_ANGLE_MAX = 24  # <= 此值 → 广角透视效果
    _APERTURE_SHALLOW = 2.0     # <= 此值 → 浅景深（背景虚化）
    _APERTURE_MODERATE = 4.0    # <= 此值 → 中等景深

    def __init__(self, config_path: Optional[str] = None):
        """
        初始化完整帧生成器

        Args:
            config_path: 配置文件路径
        """
        if config_path is None:
            config_path = Path(__file__).parent.parent.parent / "config" / "config.yaml"

        self._config_path = str(config_path)

        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = yaml.safe_load(f)

        self.output_config = self.config['output']

        # 创建输出目录
        self.output_dir = Path(self.output_config.get('composite_frame_dir', 'outputs/composite_frames'))
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self._prompt_manager = PromptManager()

        # 初始化图像生成API客户端
        self._image_generator = ImageGenerator(self._config_path)

        # v7.5.2: 初始化状态追踪器
        self._state_tracker = StateTracker()

        # v7.7.6: 角色定义（由 CompleteFrameAgent 注入）
        self._character_definitions = None

        # v7.10: 动作重写器（延迟初始化，需要 LLMProvider）
        self._action_rewriter = None

        # v7.8.2: 帧验证器（延迟初始化，需要 LLMProvider）
        self._frame_verifier = None
        self._verification_config = self.config.get('frame_verification', {})
        self._verification_enabled = self._verification_config.get('enabled', False)
        self._verification_hard_limit = self._verification_config.get('hard_limit', 20)
        self._verification_retry_delay = self._verification_config.get('retry_delay', 2.0)
        self._consecutive_fail_threshold = self._verification_config.get('consecutive_fail_threshold', 3)

        print("  [OK] CompleteFrameGenerator initialized (v7.9 Prompt精简)")

    @staticmethod
    def _is_valid_file(path: Optional[str]) -> bool:
        """检查文件路径是否有效（存在且非空）"""
        return bool(path) and os.path.exists(path) and os.path.getsize(path) > 0

    def init_frame_verifier(self, llm_provider) -> None:
        """
        初始化帧验证器（v7.8.2）
        由 CompleteFrameAgent 在注入 LLMProvider 后调用

        Args:
            llm_provider: ILLMProvider 实例（GPT-5.2 vision）
        """
        if self._verification_enabled:
            self._frame_verifier = FrameVerifier(llm_provider)
            print("    [OK] FrameVerifier initialized (8-check verification)")

    def init_action_rewriter(self, llm_provider) -> None:
        """
        初始化动作重写器（v7.10）
        由 CompleteFrameAgent 在注入 LLMProvider 后调用

        将叙事性动作描述转换为图像模型可理解的视觉状态描述，
        替代硬编码的关键词匹配方案，实现跨主题泛化。

        Args:
            llm_provider: ILLMProvider 实例
        """
        self._action_rewriter = ActionRewriter(llm_provider)
        print("    [OK] ActionRewriter initialized (action → visual state)")

    def _extract_verification_params(
        self,
        shot: ShotData,
        scene_definition=None,
        scene_reference=None,
        is_end_frame: bool = False
    ) -> dict:
        """
        从镜头数据中提取验证所需的参数（v7.9: 新增 expected_gender）

        Returns:
            dict with keys: expected_framing, expected_subject, required_elements,
                           excluded_elements, expected_gender
        """
        visual_desc = getattr(shot, 'visual_description', '') or ''
        optical_rig = getattr(shot, 'optical_rig', '') or ''
        subject = getattr(shot, 'subject', '') or ''
        environment = getattr(shot, 'environment', '') or ''

        # 1. 提取期望景别
        expected_framing = self._extract_framing_instruction(visual_desc, optical_rig)

        # 2. 期望主体
        expected_subject = subject

        # 3. 必要元素
        required_elements = []
        if scene_definition and hasattr(scene_definition, 'background_elements') and scene_definition.background_elements:
            from src.models import ElementImportance
            for elem in scene_definition.background_elements:
                if elem.importance == ElementImportance.CRITICAL:
                    required_elements.append(elem.description)

        # v7.8.8: 安全网（扩展版）：从 environment 检测人群关键词
        # v7.8.9: 移除 'packed'/'seated' 单独匹配（误触发率高），改用精确短语
        env_lower = environment.lower()
        crowd_map = {
            'audience': 'audience visible',
            'crowd': 'crowd visible',
            'spectator': 'spectators visible',
            'congregation': 'congregation visible',
            'viewer': 'viewers visible',
            'listener': 'listeners visible',
            'people watching': 'people watching visible',
            'packed audience': 'packed audience visible',
            'packed crowd': 'packed crowd visible',
            'seated audience': 'seated audience visible',
        }
        for kw, desc in crowd_map.items():
            if kw in env_lower and not any(kw in e.lower() for e in required_elements):
                required_elements.append(desc)
                break

        # 4. v7.8.5: 排除元素（非角色镜头时，排除主角/表演者）
        excluded_elements = []
        is_char_shot = self._is_character_subject(shot)
        if not is_char_shot and self._character_definitions:
            for char_def in self._character_definitions:
                # 构建排除描述：角色名 + 外观特征
                parts = []
                if char_def.name:
                    parts.append(char_def.name)
                if char_def.appearance:
                    parts.append(char_def.appearance)
                if char_def.clothing:
                    parts.append(f"wearing {char_def.clothing}")
                if parts:
                    excluded_elements.append(", ".join(parts))

        # 5. v7.9: 提取期望性别（角色镜头时，取主角色的性别）
        expected_gender = ""
        is_char_shot_for_gender = self._is_character_subject(shot)
        if is_char_shot_for_gender and self._character_definitions:
            characters_in_shot = getattr(shot, 'characters_in_shot', []) or []
            if characters_in_shot:
                # 取第一个非群体角色的性别
                char_dict = {c.character_id: c for c in self._character_definitions}
                for char_id in characters_in_shot:
                    char_id_clean = char_id.strip() if isinstance(char_id, str) else char_id
                    char_def = char_dict.get(char_id_clean) or char_dict.get(char_id_clean.lower())
                    if char_def and char_def.gender:
                        # v7.10.2: 使用共享方法判断群体角色（替代硬编码关键词）
                        if not self._is_crowd_character(char_def):
                            expected_gender = char_def.gender.upper()
                            break

        # 6. v7.10: 提取期望动作（用于 ACTION 检查）
        if is_end_frame:
            expected_action = getattr(shot, 'end_subject_action', '') or ''
        else:
            expected_action = getattr(shot, 'start_subject_action', '') or ''

        # 7. v7.10.2: 提取期望种族/肤色（角色镜头时，取主角色的种族）
        expected_ethnicity = ""
        if is_char_shot and self._character_definitions:
            characters_in_shot = getattr(shot, 'characters_in_shot', []) or []
            if characters_in_shot:
                char_dict = {c.character_id: c for c in self._character_definitions}
                for char_id in characters_in_shot:
                    char_id_clean = char_id.strip() if isinstance(char_id, str) else char_id
                    char_def = char_dict.get(char_id_clean) or char_dict.get(char_id_clean.lower())
                    if char_def and not self._is_crowd_character(char_def):
                        ethnicity = getattr(char_def, 'ethnicity', '') or ''
                        if ethnicity:
                            expected_ethnicity = ethnicity
                            break

        # 8. v7.10.3: 提取期望朝向（从动作描述中检测 "facing audience/crowd" 等）
        expected_facing = ""
        if expected_action and self._FACING_AUDIENCE_PATTERN.search(expected_action):
            expected_facing = expected_action  # 将包含朝向信息的动作描述作为期望朝向

        return {
            'expected_framing': expected_framing,
            'expected_subject': expected_subject,
            'required_elements': required_elements,
            'excluded_elements': excluded_elements,
            'expected_gender': expected_gender,
            'expected_action': expected_action,
            'expected_ethnicity': expected_ethnicity,
            'expected_facing': expected_facing,
            'is_character_shot': is_char_shot,
        }

    def generate(
        self,
        script: Script,
        four_view: Optional[FourView] = None,
        scene_reference: Optional[Union[SceneReference, MultiSceneReference]] = None,
        visual_style: Optional[str] = None,
        session_id: Optional[str] = None
    ) -> List[Tuple[str, Optional[str]]]:
        """
        为每个镜头生成完整帧（v7.3 智能首尾帧）

        Args:
            script: 剧本对象
            four_view: 四视图参考（用于主体一致性）
            scene_reference: 场景参考（SceneReference 或 MultiSceneReference）
            visual_style: 视觉风格（可选）
            session_id: 会话ID（可选，用于文件命名一致性）

        Returns:
            List[Tuple[str, Optional[str]]]: 每个镜头的(首帧路径, 尾帧路径或None)列表
        """
        if session_id is None:
            session_id = datetime.now().strftime("%Y%m%d_%H%M%S")

        print(f"  [CompleteFrameGenerator] Generating frames (session: {session_id})...")

        # 判断是否为多场景模式
        is_multi_scene = isinstance(scene_reference, MultiSceneReference)
        if is_multi_scene:
            print(f"    Using multi-scene mode ({len(scene_reference.scenes)} scenes)")

        complete_frames = []
        shots = script.shots if script.shots else []
        total_shots = len(shots)

        # 统计需要尾帧的镜头数量
        end_frame_count = sum(1 for shot in shots if getattr(shot, 'use_end_frame', True))
        print(f"    Shots requiring end frames: {end_frame_count}/{total_shots}")

        # v7.7.3: 用于存储上一镜的尾帧路径（智能参考图选择）
        previous_end_frame = None
        previous_shot = None

        for i, shot in enumerate(shots):
            # 获取该镜头对应的场景参考
            current_scene = self._get_scene_for_shot(scene_reference, shot, i)
            scene_name = current_scene.scene_name if current_scene and current_scene.scene_name else "default"
            use_end_frame = getattr(shot, 'use_end_frame', True)
            # v7.9: 全局开关 — 配置 skip_end_frame: true 可跳过所有尾帧生成
            if self.config.get('skip_end_frame', False):
                use_end_frame = False
            shot_type = getattr(shot, 'shot_type', 'dynamic')

            # v7.5: 获取场景定义（用于智能背景元素）
            scene_def = self._get_scene_definition(script, shot)

            print(f"    Generating shot {i+1}/{total_shots} (scene: {scene_name[:20]}, type: {shot_type}, end_frame: {use_end_frame})...")

            # v7.5.2 FIX: 先从shot数据中提取并更新当前镜头的START状态
            # 这样在验证连续性时，当前镜头的状态就已经存在了
            self._update_character_state_from_shot(shot, i, is_end_frame=False)

            # v7.5.2: 如果不是第一个镜头，验证与前一个镜头的连续性
            # 此时 shot i-1 的 END 状态和 shot i 的 START 状态都已存在
            if i > 0:
                print(f"    🔍 验证与镜头 {i} 的连续性...")
                is_continuous, issues = self._state_tracker.validate_all_continuity(
                    from_shot=i-1,
                    to_shot=i
                )

                if not is_continuous:
                    print(f"    ⚠️ 镜头 {i+1} 连续性问题:")
                    for category, category_issues in issues.items():
                        if category_issues:
                            print(f"      {category}:")
                            for issue in category_issues:
                                print(f"        - {issue}")

            # 添加请求间延迟以避免 API 限流（除了第一个请求）
            if i > 0:
                import time
                delay = self._verification_retry_delay
                print(f"    ⏳ 等待 {delay} 秒以避免 API 限流...")
                time.sleep(delay)

            # 生成首帧
            start_frame = self._generate_start_frame(
                shot=shot,
                shot_index=i,
                four_view=four_view,
                scene_reference=current_scene,
                scene_definition=scene_def,
                visual_style=visual_style,
                session_id=session_id,
                previous_end_frame=previous_end_frame,  # v7.7.3: 传递上一镜尾帧
                previous_shot=previous_shot  # v7.7.3: 传递上一镜数据
            )

            if start_frame is None:
                print(f"    [WARNING] Shot {i+1} start frame generation failed, skipping...")
                continue

            print(f"    [OK] Shot {i+1} start frame done")

            # v7.5.2 NOTE: START状态已在生成帧之前更新，这里不需要再次更新

            # v7.3: 根据 use_end_frame 决定是否生成尾帧
            end_frame = None
            if use_end_frame:
                print(f"    Generating end frame for shot {i+1}...")
                # 在生成尾帧前也添加延迟
                import time
                delay = self._verification_retry_delay
                print(f"    ⏳ 等待 {delay} 秒以避免 API 限流...")
                time.sleep(delay)

                end_frame = self._generate_end_frame(
                    shot=shot,
                    shot_index=i,
                    four_view=four_view,
                    scene_reference=current_scene,
                    scene_definition=scene_def,
                    visual_style=visual_style,
                    session_id=session_id,
                    previous_end_frame=previous_end_frame,
                    previous_shot=previous_shot
                )
                if end_frame:
                    print(f"    [OK] Shot {i+1} end frame done")
                    # v7.5.2: 更新角色状态（尾帧）
                    self._update_character_state_from_shot(shot, i, is_end_frame=True)
                else:
                    print(f"    [WARNING] Shot {i+1} end frame generation failed")

            complete_frames.append((start_frame, end_frame))

            # v7.7.3: 更新上一镜信息（用于下一镜的智能参考图选择）
            previous_end_frame = end_frame
            previous_shot = shot

        if not complete_frames:
            raise RuntimeError("All frame generations failed, cannot proceed")

        print(f"  [OK] Frame generation done ({len(complete_frames)} shots, {sum(1 for _, e in complete_frames if e)} with end frames)")
        return complete_frames

    def _select_reference_images_for_shot(
        self,
        shot: ShotData,
        shot_index: int,  # v7.7.3: 新增
        multi_character_four_view: Optional['MultiCharacterFourView'],
        scene_reference: Optional[SceneReference],
        previous_end_frame: Optional[str] = None,  # v7.7.3: 新增
        previous_shot: Optional[ShotData] = None  # v7.7.3: 新增
    ) -> List[str]:
        """
        根据镜头中的角色数量，智能选择参考图（v7.7.3 增强版）

        逻辑（v7.7.3 更新）：
        1. 优先级1：如果满足条件，使用上一镜尾帧（最强连续性）
        2. 优先级2：按 characters_in_shot 顺序添加角色四视图（最多3个）
        3. 优先级3：如果还有空位（<3张），添加场景参考图

        使用上一镜尾帧的条件：
        - 不是第一个镜头
        - 上一镜有尾帧
        - 同一场景（scene_id 相同）
        - 同样的角色（characters_in_shot 相同）

        Args:
            shot: 镜头数据
            shot_index: 镜头索引（v7.7.3 新增）
            multi_character_four_view: 多角色四视图
            scene_reference: 场景参考图
            previous_end_frame: 上一镜尾帧路径（v7.7.3 新增）
            previous_shot: 上一镜数据（v7.7.3 新增）

        Returns:
            参考图路径列表（最多3张）
        """
        reference_images = []

        # v7.7.3: 优先级1 - 检查是否可以使用上一镜尾帧
        can_use_previous_frame = False
        if shot_index > 0 and previous_end_frame and previous_shot:
            # 检查条件
            current_scene_id = getattr(shot, 'scene_id', None)
            previous_scene_id = getattr(previous_shot, 'scene_id', None)
            current_characters = getattr(shot, 'characters_in_shot', [])
            previous_characters = getattr(previous_shot, 'characters_in_shot', [])

            # 判断是否满足使用上一镜尾帧的条件
            same_scene = current_scene_id and previous_scene_id and current_scene_id == previous_scene_id
            same_characters = current_characters == previous_characters
            end_frame_exists = self._is_valid_file(previous_end_frame) if previous_end_frame else False

            can_use_previous_frame = same_scene and same_characters and end_frame_exists

            if can_use_previous_frame:
                reference_images.append(previous_end_frame)
                print(f"    ✨ 使用上一镜尾帧作为参考（连续性优先）: {os.path.basename(previous_end_frame)}")
                print(f"       原因：同一场景 ({current_scene_id}) + 同样角色 ({current_characters})")
            elif shot_index > 0:
                # 输出为什么不能使用上一镜尾帧
                reasons = []
                if not same_scene:
                    reasons.append(f"场景切换 ({previous_scene_id} → {current_scene_id})")
                if not same_characters:
                    reasons.append(f"角色变化 ({previous_characters} → {current_characters})")
                if not end_frame_exists:
                    reasons.append("上一镜无尾帧")
                if reasons:
                    print(f"    ℹ️  不使用上一镜尾帧：{', '.join(reasons)}")

        # 优先级2：添加角色参考图（按 characters_in_shot 顺序，v7.10: 跳过群体角色）
        characters_in_shot = getattr(shot, 'characters_in_shot', [])
        char_dict = {c.character_id: c for c in self._character_definitions} if self._character_definitions else {}
        if characters_in_shot and multi_character_four_view:
            # 如果已经使用了上一镜尾帧，最多再添加2个角色四视图
            max_char_refs = 3 - len(reference_images)
            for char_id in characters_in_shot[:max_char_refs]:
                # v7.10: 跳过群体角色的四视图
                char_id_clean = char_id.strip() if isinstance(char_id, str) else char_id
                char_def = char_dict.get(char_id_clean) or char_dict.get(char_id_clean.lower())
                if char_def and self._is_crowd_character(char_def):
                    print(f"    跳过群体角色 {char_id} 的四视图")
                    continue
                char_four_view_path = multi_character_four_view.get_four_view_path(char_id)
                if char_four_view_path and self._is_valid_file(char_four_view_path):
                    reference_images.append(char_four_view_path)
                    print(f"    添加角色 {char_id} 的四视图: {os.path.basename(char_four_view_path)}")

        # 优先级3：如果还有空位，添加场景参考图
        # v7.15: 只添加图片文件，排除文字版情绪板
        if len(reference_images) < 3 and scene_reference:
            scene_path = scene_reference.image_path or getattr(scene_reference, 'scene_image_path', None)
            if scene_path and self._is_valid_file(scene_path):
                # v7.15: 检查是否为图片文件
                if scene_path.lower().endswith(('.png', '.jpg', '.jpeg', '.webp', '.gif')):
                    reference_images.append(scene_path)
                    print(f"    添加场景参考图: {os.path.basename(scene_path)}")
                else:
                    print(f"    ℹ️ 跳过非图片场景参考: {os.path.basename(scene_path)}")

        # v7.7.6 回退逻辑：如果没有角色参考图（characters_in_shot 为空或未匹配），
        # 但镜头有主体（has_subject），则添加非群体角色的四视图作为回退
        has_character_ref = any(
            ref != (scene_reference.image_path if scene_reference else None)
            and ref != (getattr(scene_reference, 'scene_image_path', None) if scene_reference else None)
            for ref in reference_images
        )
        if not has_character_ref and multi_character_four_view and getattr(shot, 'has_subject_in_shot', True) and self._is_character_subject(shot):
            for char_id, char_path in multi_character_four_view.individual_four_views.items():
                # v7.10: 回退时也跳过群体角色
                char_def = char_dict.get(char_id) or char_dict.get(char_id.lower())
                if char_def and self._is_crowd_character(char_def):
                    continue
                if self._is_valid_file(char_path) and len(reference_images) < 3:
                    reference_images.append(char_path)
                    print(f"    回退：添加角色 {char_id} 的四视图（characters_in_shot 为空）")

        return reference_images

    def _get_scene_definition(
        self,
        script: Script,
        shot: ShotData
    ) -> Optional['SceneDefinition']:
        """
        获取指定镜头对应的场景定义（v7.5）

        Args:
            script: 剧本对象
            shot: 镜头数据

        Returns:
            SceneDefinition: 该镜头对应的场景定义，如果没有则返回 None
        """
        if not script.scene_definitions:
            return None

        scene_id = getattr(shot, 'scene_id', None)
        if not scene_id:
            return None

        # 根据 scene_id 查找对应的 SceneDefinition
        for scene_def in script.scene_definitions:
            if scene_def.scene_id == scene_id:
                return scene_def

        return None

    # v7.10: 群体角色检测 — 委托给共享模块 crowd_detection
    def _is_crowd_character(self, char_def) -> bool:
        """判断角色定义是否为群体/观众角色（v7.10 共享方法）"""
        return is_crowd_character(char_def)

    def _get_character_description_for_shot(self, shot: ShotData) -> str:
        """
        根据镜头中的角色列表，查找角色定义并构建简洁的外观描述（v7.7.6）

        Args:
            shot: 镜头数据

        Returns:
            str: 角色外观描述（如 "28-year-old male, 180cm athletic build, short black hair, navy suit"），
                 如果没有角色定义则返回空字符串
        """
        if not self._character_definitions:
            return ""

        characters_in_shot = getattr(shot, 'characters_in_shot', [])

        # 如果 characters_in_shot 为空，且镜头有主体且是角色镜头，回退到第一个非群体角色
        # v7.10.2 fix: 不再注入所有角色（多角色场景中会导致不相关角色被注入）
        if not characters_in_shot and getattr(shot, 'has_subject_in_shot', True) and self._is_character_subject(shot):
            for c in self._character_definitions:
                if not self._is_crowd_character(c):
                    characters_in_shot = [c.character_id]
                    break

        if not characters_in_shot:
            return ""

        # 构建角色定义字典
        char_dict = {c.character_id: c for c in self._character_definitions}

        descs = []
        for char_id in characters_in_shot:
            char_id = char_id.strip() if isinstance(char_id, str) else char_id
            # v7.8.10: 大小写不敏感匹配（剧本中可能是 CHAR_A 或 char_a）
            char_def = char_dict.get(char_id) or char_dict.get(char_id.lower())
            if char_def:
                # v7.10: 跳过群体角色（audience/crowd 等），它们不是具体角色
                if self._is_crowd_character(char_def):
                    continue

                # v7.8.10: 性别前置 + 强化关键特征（图像模型容易忽略后面的描述）
                parts = []
                if char_def.gender:
                    parts.append(char_def.gender.upper())  # FEMALE / MALE 大写强调
                if char_def.age:
                    parts.append(f"{char_def.age}-year-old")
                if char_def.appearance:
                    parts.append(char_def.appearance)
                if char_def.clothing:
                    parts.append(f"wearing {char_def.clothing}")
                if not parts:
                    continue
                desc = f"{char_def.name}: {', '.join(parts)}"
                descs.append(desc)

        return "; ".join(descs) if descs else ""

    def _get_scene_for_shot(
        self,
        scene_reference: Optional[Union[SceneReference, MultiSceneReference]],
        shot: ShotData,
        shot_index: int
    ) -> Optional[SceneReference]:
        """
        获取指定镜头对应的场景参考

        v7.10: mood board 模式下 scene_reference 直接是 SceneReference，
        所有镜头共享同一张情绪板。兼容旧的 MultiSceneReference 模式。
        """
        if scene_reference is None:
            return None

        # v7.10: mood board 模式 — 直接返回
        if isinstance(scene_reference, SceneReference):
            return scene_reference

        if isinstance(scene_reference, MultiSceneReference):
            # 兼容旧的多场景模式
            scene_id = getattr(shot, 'scene_id', None)
            if scene_id and hasattr(scene_reference, 'get_scene_by_id'):
                scene = scene_reference.get_scene_by_id(scene_id)
                if scene:
                    return scene
            return scene_reference.get_scene_for_shot(shot_index)

        return None

    def _generate_start_frame(
        self,
        shot: ShotData,
        shot_index: int,
        four_view: Optional[Union[FourView, 'MultiCharacterFourView']] = None,
        scene_reference: Optional[SceneReference] = None,
        scene_definition: Optional['SceneDefinition'] = None,
        visual_style: Optional[str] = None,
        session_id: Optional[str] = None,
        previous_end_frame: Optional[str] = None,  # v7.7.3: 上一镜尾帧
        previous_shot: Optional[ShotData] = None  # v7.7.3: 上一镜数据
    ) -> Optional[str]:
        """
        生成首帧（主体+背景）（v7.7.3 智能参考图选择）

        Args:
            shot: 镜头数据
            shot_index: 镜头索引
            four_view: 四视图参考
            scene_reference: 场景参考
            scene_definition: 场景定义（v7.5 新增，用于智能背景元素）
            visual_style: 视觉风格
            session_id: 会话ID
            previous_end_frame: 上一镜尾帧路径（v7.7.3 新增）
            previous_shot: 上一镜数据（v7.7.3 新增）

        Returns:
            str: 图片路径，失败返回 None
        """
        timestamp = session_id or datetime.now().strftime("%Y%m%d_%H%M%S")

        # 获取镜头信息（v7.7.5: 只提取图像生成需要的字段）
        subject = getattr(shot, 'subject', '') or ''
        environment = getattr(shot, 'environment', '') or ''
        visual_desc = getattr(shot, 'visual_description', '') or ''
        optical_rig = getattr(shot, 'optical_rig', '') or ''

        # 获取首帧特定信息
        frame_intention = getattr(shot, 'start_frame_intention', '') or ''
        subject_action = getattr(shot, 'start_subject_action', '') or ''

        # v7.12: 获取分镜细节字段
        # v7.13: 新增 foreground, midground, background 三层景深字段
        shot_size = getattr(shot, 'shot_size', '') or ''
        camera_angle = getattr(shot, 'camera_angle', '') or ''
        subject_pose = getattr(shot, 'subject_pose', '') or ''
        subject_position = getattr(shot, 'subject_position', '') or ''
        subject_state = getattr(shot, 'subject_state', '') or ''
        appendage_state = getattr(shot, 'appendage_state', '') or ''
        lighting_detail = getattr(shot, 'lighting_detail', '') or ''
        atmosphere = getattr(shot, 'atmosphere', '') or ''
        background_detail = getattr(shot, 'background_detail', '') or ''
        foreground = getattr(shot, 'foreground', '') or ''
        midground = getattr(shot, 'midground', '') or ''
        background = getattr(shot, 'background', '') or ''
        prop_state = getattr(shot, 'prop_state', '') or ''
        composition_hint = getattr(shot, 'composition_hint', '') or ''

        # v7.7.6: 获取角色外观描述
        character_desc = self._get_character_description_for_shot(shot)

        # v7.8.2: 判断是否为角色主体镜头
        is_char_shot = self._is_character_subject(shot)
        # v7.15: 详细日志
        chars_in_shot = getattr(shot, 'characters_in_shot', []) or []
        print(f"      📋 镜头判断: subject='{subject[:30]}...', chars_in_shot={chars_in_shot}, is_char_shot={is_char_shot}")
        if not is_char_shot:
            print(f"      ⚠️  非角色主体镜头! 跳过角色注入")

        # 构建提示词（v7.12: 分镜细节字段支持）
        prompt = self._build_frame_prompt(
            subject=subject,
            environment=environment,
            visual_desc=visual_desc,
            optical_rig=optical_rig,
            frame_intention=frame_intention,
            subject_action=subject_action,
            scene_reference=scene_reference,
            scene_definition=scene_definition,
            character_desc=character_desc,
            is_character_shot=is_char_shot,
            shot_size=shot_size,
            camera_angle=camera_angle,
            subject_pose=subject_pose,
            subject_position=subject_position,
            subject_state=subject_state,
            appendage_state=appendage_state,
            lighting_detail=lighting_detail,
            atmosphere=atmosphere,
            background_detail=background_detail,
            foreground=foreground,
            midground=midground,
            background=background,
            prop_state=prop_state,
            composition_hint=composition_hint
        )

        # 生成图片
        image_filename = f"{timestamp}_shot{shot_index+1:02d}_start.png"
        image_path = self.output_dir / image_filename

        try:
            # v7.7.3: 智能选择参考图（支持上一镜尾帧）
            # v7.8.2: 非角色镜头跳过角色四视图
            reference_images = []

            # 判断是否为多角色四视图
            if isinstance(four_view, MultiCharacterFourView):
                if is_char_shot:
                    # 角色镜头：使用智能选择逻辑（v7.7.3 增强版）
                    reference_images = self._select_reference_images_for_shot(
                        shot=shot,
                        shot_index=shot_index,
                        multi_character_four_view=four_view,
                        scene_reference=scene_reference,
                        previous_end_frame=previous_end_frame,
                        previous_shot=previous_shot
                    )
                else:
                    # v7.8.10: 非角色镜头跳过角色四视图，但保留场景参考图（环境一致性）
                    # v7.8.3 原逻辑跳过所有参考图导致场景完全错误（如音乐厅变客厅）
                    print(f"      ℹ️  非角色主体镜头：跳过角色四视图，仅使用场景参考图")
                    if scene_reference:
                        scene_path = scene_reference.image_path or getattr(scene_reference, 'scene_image_path', None)
                        # v7.15: 检查是否为图片文件
                        if scene_path and Path(scene_path).exists() and Path(scene_path).stat().st_size > 0:
                            if scene_path.lower().endswith(('.png', '.jpg', '.jpeg', '.webp', '.gif')):
                                reference_images.append(scene_path)
                                print(f"      添加场景参考图: {Path(scene_path).name}")
                            else:
                                print(f"      ℹ️  跳过非图片场景参考: {Path(scene_path).name}")
            else:
                # 单角色或旧逻辑
                if four_view and is_char_shot:
                    four_view_path = None
                    if hasattr(four_view, 'four_view_path'):
                        four_view_path = four_view.four_view_path
                    elif hasattr(four_view, 'individual_four_views') and four_view.individual_four_views:
                        first_char_id = list(four_view.individual_four_views.keys())[0]
                        four_view_path = four_view.individual_four_views[first_char_id]

                    if four_view_path and Path(four_view_path).exists() and Path(four_view_path).stat().st_size > 0:
                        reference_images.append(four_view_path)

                # v7.8.10: 场景参考图始终传入（不再受 is_char_shot 门控）
                if scene_reference and scene_reference.image_path and Path(scene_reference.image_path).exists() and Path(scene_reference.image_path).stat().st_size > 0:
                    reference_images.append(scene_reference.image_path)

            # 根据参考图数量选择生成方式
            if len(reference_images) >= 2:
                self._image_generator.generate_with_multiple_references(
                    prompt=prompt,
                    reference_image_paths=reference_images,
                    output_path=str(image_path)
                )
            elif len(reference_images) == 1:
                self._image_generator.generate_with_reference(
                    prompt=prompt,
                    reference_image_path=reference_images[0],
                    output_path=str(image_path)
                )
            else:
                self._image_generator.generate(prompt, str(image_path))

            # 验证生成的文件是否有效
            if image_path.exists() and image_path.stat().st_size > 0:
                # v7.8.2: 帧验证-重试
                if self._frame_verifier and self._verification_enabled:
                    v_params = self._extract_verification_params(
                        shot, scene_definition, scene_reference, is_end_frame=False
                    )
                    result = self._frame_verifier.verify_frame(
                        image_path=str(image_path),
                        shot=shot,
                        shot_index=shot_index,
                        **v_params
                    )
                    if not result.passed:
                        print(f"      ⚠️ 验证失败: {'; '.join(result.failures) if result.failures else '(解析异常，无具体失败项)'}")
                        print(f"      📋 GPT响应: {result.raw_response[:200]}")
                        # v7.8.4: 持续重试直到通过或达到上限
                        retry_frame = self._retry_with_feedback(
                            original_prompt=prompt,
                            failures=result.failures,
                            reference_images=reference_images,
                            shot_index=shot_index,
                            session_id=timestamp,
                            is_end_frame=False,
                            verification_params=v_params,
                            original_image_path=str(image_path)
                        )
                        if retry_frame:
                            return retry_frame
                        # 所有重试文件均无效，回退到原始帧
                        print(f"      ⚠️ 所有重试文件无效，使用原始帧")
                return str(image_path)
            else:
                print(f"      [FAILED] Frame file is empty or missing")
                return None

        except Exception as e:
            print(f"      [FAILED] Frame generation failed: {e}")
            return None

    def _generate_end_frame(
        self,
        shot: ShotData,
        shot_index: int,
        four_view: Optional[Union[FourView, 'MultiCharacterFourView']] = None,
        scene_reference: Optional[SceneReference] = None,
        scene_definition: Optional['SceneDefinition'] = None,
        visual_style: Optional[str] = None,
        session_id: Optional[str] = None,
        previous_end_frame: Optional[str] = None,
        previous_shot: Optional[ShotData] = None
    ) -> Optional[str]:
        """
        生成尾帧（v7.3 智能首尾帧）

        Args:
            shot: 镜头数据
            shot_index: 镜头索引
            four_view: 四视图参考
            scene_reference: 场景参考
            scene_definition: 场景定义（v7.5 新增，用于智能背景元素）
            visual_style: 视觉风格
            session_id: 会话ID

        Returns:
            str: 图片路径，失败返回 None
        """
        timestamp = session_id or datetime.now().strftime("%Y%m%d_%H%M%S")

        # 获取镜头信息（v7.7.5: 只提取图像生成需要的字段）
        subject = getattr(shot, 'subject', '') or ''
        environment = getattr(shot, 'environment', '') or ''
        visual_desc = getattr(shot, 'visual_description', '') or ''
        optical_rig = getattr(shot, 'optical_rig', '') or ''

        # 获取尾帧特定信息
        frame_intention = getattr(shot, 'end_frame_intention', '') or ''
        subject_action = getattr(shot, 'end_subject_action', '') or ''
        transition_desc = getattr(shot, 'transition_description', '') or ''

        # v7.12: 获取分镜细节字段
        # v7.13: 新增 foreground, midground, background 三层景深字段
        shot_size = getattr(shot, 'shot_size', '') or ''
        camera_angle = getattr(shot, 'camera_angle', '') or ''
        subject_pose = getattr(shot, 'subject_pose', '') or ''
        subject_position = getattr(shot, 'subject_position', '') or ''
        subject_state = getattr(shot, 'subject_state', '') or ''
        appendage_state = getattr(shot, 'appendage_state', '') or ''
        lighting_detail = getattr(shot, 'lighting_detail', '') or ''
        atmosphere = getattr(shot, 'atmosphere', '') or ''
        background_detail = getattr(shot, 'background_detail', '') or ''
        foreground = getattr(shot, 'foreground', '') or ''
        midground = getattr(shot, 'midground', '') or ''
        background = getattr(shot, 'background', '') or ''
        prop_state = getattr(shot, 'prop_state', '') or ''
        composition_hint = getattr(shot, 'composition_hint', '') or ''

        # v7.7.6: 获取角色外观描述
        character_desc = self._get_character_description_for_shot(shot)

        # v7.8.2: 判断是否为角色主体镜头
        is_char_shot = self._is_character_subject(shot)

        # 构建尾帧提示词（v7.12: 分镜细节字段支持）
        prompt = self._build_end_frame_prompt(
            subject=subject,
            environment=environment,
            visual_desc=visual_desc,
            optical_rig=optical_rig,
            frame_intention=frame_intention,
            subject_action=subject_action,
            transition_desc=transition_desc,
            scene_reference=scene_reference,
            scene_definition=scene_definition,
            character_desc=character_desc,
            is_character_shot=is_char_shot,
            shot_size=shot_size,
            camera_angle=camera_angle,
            subject_pose=subject_pose,
            subject_position=subject_position,
            subject_state=subject_state,
            appendage_state=appendage_state,
            lighting_detail=lighting_detail,
            atmosphere=atmosphere,
            background_detail=background_detail,
            foreground=foreground,
            midground=midground,
            background=background,
            prop_state=prop_state,
            composition_hint=composition_hint
        )

        # 生成图片
        image_filename = f"{timestamp}_shot{shot_index+1:02d}_end.png"
        image_path = self.output_dir / image_filename

        try:
            # v7.5.2.2: 智能选择参考图
            # v7.8.2: 非角色镜头跳过角色四视图
            reference_images = []

            # 判断是否为多角色四视图
            if isinstance(four_view, MultiCharacterFourView):
                if is_char_shot:
                    # 使用智能选择逻辑（v7.10.2: 传递上一镜尾帧用于连续性参考）
                    reference_images = self._select_reference_images_for_shot(
                        shot=shot,
                        shot_index=shot_index,
                        multi_character_four_view=four_view,
                        scene_reference=scene_reference,
                        previous_end_frame=previous_end_frame,
                        previous_shot=previous_shot
                    )
                else:
                    # v7.8.10: 非角色镜头跳过角色四视图，但保留场景参考图（环境一致性）
                    print(f"      ℹ️  非角色主体尾帧：跳过角色四视图，仅使用场景参考图")
                    if scene_reference:
                        scene_path = scene_reference.image_path or getattr(scene_reference, 'scene_image_path', None)
                        # v7.15: 检查是否为图片文件
                        if scene_path and Path(scene_path).exists() and Path(scene_path).stat().st_size > 0:
                            if scene_path.lower().endswith(('.png', '.jpg', '.jpeg', '.webp', '.gif')):
                                reference_images.append(scene_path)
                                print(f"      添加场景参考图: {Path(scene_path).name}")
                            else:
                                print(f"      ℹ️  跳过非图片场景参考: {Path(scene_path).name}")
            else:
                # 单角色或旧逻辑
                if four_view and is_char_shot:
                    four_view_path = None
                    if hasattr(four_view, 'four_view_path'):
                        four_view_path = four_view.four_view_path
                    elif hasattr(four_view, 'individual_four_views') and four_view.individual_four_views:
                        first_char_id = list(four_view.individual_four_views.keys())[0]
                        four_view_path = four_view.individual_four_views[first_char_id]

                    if four_view_path and Path(four_view_path).exists() and Path(four_view_path).stat().st_size > 0:
                        reference_images.append(four_view_path)

                # v7.8.10: 场景参考图始终传入（不再受 is_char_shot 门控）
                if scene_reference and scene_reference.image_path and Path(scene_reference.image_path).exists() and Path(scene_reference.image_path).stat().st_size > 0:
                    reference_images.append(scene_reference.image_path)

            # 根据参考图数量选择生成方式
            if len(reference_images) >= 2:
                self._image_generator.generate_with_multiple_references(
                    prompt=prompt,
                    reference_image_paths=reference_images,
                    output_path=str(image_path)
                )
            elif len(reference_images) == 1:
                self._image_generator.generate_with_reference(
                    prompt=prompt,
                    reference_image_path=reference_images[0],
                    output_path=str(image_path)
                )
            else:
                self._image_generator.generate(prompt, str(image_path))

            # 验证生成的文件是否有效
            if image_path.exists() and image_path.stat().st_size > 0:
                # v7.8.2: 帧验证-重试
                if self._frame_verifier and self._verification_enabled:
                    v_params = self._extract_verification_params(
                        shot, scene_definition, scene_reference, is_end_frame=True
                    )
                    result = self._frame_verifier.verify_frame(
                        image_path=str(image_path),
                        shot=shot,
                        shot_index=shot_index,
                        is_end_frame=True,
                        **v_params
                    )
                    if not result.passed:
                        print(f"      ⚠️ 尾帧验证失败: {'; '.join(result.failures) if result.failures else '(解析异常，无具体失败项)'}")
                        print(f"      📋 GPT响应: {result.raw_response[:200]}")
                        # v7.8.4: 持续重试直到通过或达到上限
                        retry_frame = self._retry_with_feedback(
                            original_prompt=prompt,
                            failures=result.failures,
                            reference_images=reference_images,
                            shot_index=shot_index,
                            session_id=timestamp,
                            is_end_frame=True,
                            verification_params=v_params,
                            original_image_path=str(image_path)
                        )
                        if retry_frame:
                            return retry_frame
                        # 所有重试文件均无效，回退到原始帧
                        print(f"      ⚠️ 尾帧所有重试文件无效，使用原始帧")
                return str(image_path)
            else:
                print(f"      [FAILED] End frame file is empty or missing")
                return None

        except Exception as e:
            print(f"      [FAILED] End frame generation failed: {e}")
            return None

    def _extract_scene_elements(
        self,
        environment: str,
        scene_definition=None,
        scene_reference=None,
        is_end_frame: bool = False
    ) -> tuple:
        """
        提取场景必要元素和额外元素（v7.10 重构：首帧/尾帧共用）

        从 background_elements、scene_reference、environment 三层提取，
        返回 (scene_must_include, scene_extras) 两个字符串。
        """
        scene_must_include = ""
        scene_extras = ""

        if scene_definition and scene_definition.has_background_elements():
            from src.models import ElementImportance
            critical = []
            high = []
            for elem in scene_definition.background_elements:
                if elem.importance == ElementImportance.CRITICAL:
                    critical.append(elem.description)
                elif elem.importance == ElementImportance.HIGH:
                    high.append(elem.description)
            if critical:
                scene_must_include = "\nMUST INCLUDE: " + ". ".join(critical[:2]) + "."
            if high:
                scene_extras = "\nAlso include: " + ". ".join(high[:2]) + "."
        else:
            if scene_definition:
                frame_label = "尾帧：" if is_end_frame else ""
                print(f"      ⚠️ {frame_label}场景 {getattr(scene_definition, 'scene_id', '?')} 无 background_elements（可能 JSON 解析失败）")
            if scene_reference:
                background_people = getattr(scene_reference, 'background_people', 'NONE') or 'NONE'
                if background_people.upper() != 'NONE' and background_people.strip():
                    scene_must_include = f"\nMUST INCLUDE: {background_people}."

        # 安全网：从 environment 字段自动检测人群关键词
        if not scene_must_include or not any(kw in scene_must_include.lower() for kw in ['audience', 'crowd', 'spectator', 'people', 'viewer']):
            env_lower = environment.lower()
            for kw, desc in self._CROWD_KEYWORDS.items():
                if kw in env_lower:
                    if scene_must_include:
                        scene_must_include += f" {desc}."
                    else:
                        scene_must_include = f"\nMUST INCLUDE: {desc}."
                    break

        return scene_must_include, scene_extras

    def _build_frame_prompt(
        self,
        subject: str,
        environment: str,
        visual_desc: str,
        optical_rig: str,
        frame_intention: str,
        subject_action: str,
        scene_reference: Optional[SceneReference] = None,
        scene_definition: Optional['SceneDefinition'] = None,
        character_desc: str = "",
        is_character_shot: bool = True,
        # v7.12: 分镜细节字段
        shot_size: str = "",
        camera_angle: str = "",
        subject_pose: str = "",
        subject_position: str = "",
        subject_state: str = "",
        appendage_state: str = "",
        lighting_detail: str = "",
        atmosphere: str = "",
        background_detail: str = "",
        # v7.13: 三层景深字段
        foreground: str = "",
        midground: str = "",
        background: str = "",
        prop_state: str = "",
        composition_hint: str = ""
    ) -> str:
        """
        构建首帧提示词（v7.9 精简版）

        原则：正面描述，60-80 词，质量控制交由 FrameVerifier。
        """
        # 将 optical_rig 转换为视觉效果（图像模型不理解设备型号）
        camera_effect = self._convert_optical_rig_to_effect(optical_rig) if optical_rig else ""

        # v7.8.2: 提取景别/构图指令
        framing_instruction = self._extract_framing_instruction(visual_desc, optical_rig)

        # 合并 frame_intention 和 subject_action
        action_desc = subject_action or frame_intention or "Natural pose appropriate to the scene"
        if subject_action and frame_intention and subject_action != frame_intention:
            has_facing = any(kw in subject_action.lower() for kw in self._FACING_KEYWORDS)
            if not has_facing and frame_intention:
                action_desc = f"{subject_action}. {frame_intention}"
            else:
                action_desc = subject_action

        # v7.10: 提取场景必要元素（共享方法）
        scene_must_include, scene_extras = self._extract_scene_elements(
            environment, scene_definition, scene_reference, is_end_frame=False
        )

        character_line = ""
        if is_character_shot and character_desc:
            character_line = f"\nCHARACTER: {character_desc}"

        # v7.8.3: 非角色镜头 — 清洗角色名 + 强化排除指令
        exclusion_line = ""
        if not is_character_shot:
            # 从 subject/environment/action 中移除角色名
            subject = self._sanitize_text_for_non_character_shot(subject)
            environment = self._sanitize_text_for_non_character_shot(environment)
            action_desc = self._sanitize_text_for_non_character_shot(action_desc)
            visual_desc = self._sanitize_text_for_non_character_shot(visual_desc)

            subject_lower = subject.lower()

            # v7.10.3: 强化排除约束 — 明确禁止主角/表演者出现在非角色镜头中
            if any(re.search(p, subject_lower) for p in AUDIENCE_SHOT_PATTERNS):
                exclusion_line = (
                    "\nCRITICAL: Audience reaction shot. Camera is positioned IN the audience area, "
                    "facing the seated spectators. The stage and any performers are BEHIND the camera "
                    "and MUST NOT appear in this frame. Show ONLY audience members' faces and reactions."
                )
            elif any(re.search(p, subject_lower) for p in INSTRUMENT_DETAIL_PATTERNS):
                exclusion_line = (
                    "\nCRITICAL: Instrument detail shot. Extreme close-up of mechanics ONLY: "
                    "hammers, strings, keys, or instrument parts filling the entire frame. "
                    "No human figures, hands, or performers visible."
                )
            else:
                # 通用非角色镜头排除
                exclusion_line = (
                    "\nCRITICAL: This shot focuses on environment/objects only. "
                    "No main characters or performers should appear in this frame."
                )

        # v7.8.2: 景别行（最高优先级）
        framing_line = f"\n{framing_instruction}" if framing_instruction else ""

        # v7.12: 分镜细节字段（shot_size, camera_angle, subject_pose 等）
        detail_parts = []
        if shot_size:
            detail_parts.append(f"Shot: {shot_size}.")
        if camera_angle:
            detail_parts.append(f"Angle: {camera_angle}.")
        if subject_pose:
            detail_parts.append(f"Pose: {subject_pose}.")
        if subject_position:
            detail_parts.append(f"Position: {subject_position}.")
        if subject_state:
            detail_parts.append(f"State: {subject_state}.")
        if appendage_state:
            detail_parts.append(f"Appendage: {appendage_state}.")
        if lighting_detail:
            detail_parts.append(f"Lighting: {lighting_detail}.")
        if atmosphere:
            detail_parts.append(f"Atmosphere: {atmosphere}.")
        if background_detail:
            detail_parts.append(f"Background: {background_detail}.")
        # v7.13: 三层景深（前景/中景/背景）
        if foreground:
            detail_parts.append(f"Foreground: {foreground}.")
        if midground:
            detail_parts.append(f"Midground: {midground}.")
        if background:
            detail_parts.append(f"Background layer: {background}.")
        if prop_state:
            detail_parts.append(f"Props: {prop_state}.")
        if composition_hint:
            detail_parts.append(f"Composition: {composition_hint}.")

        detail_line = f"\n{' '.join(detail_parts)}" if detail_parts else ""

        # v7.8.10: 非角色镜头也需要参考图指导（场景参考图已恢复传入）
        ref_guidance = ""
        if is_character_shot:
            ref_guidance = "\nReference: character appearance and scene environment."
        else:
            ref_guidance = "\nReference: environment and lighting only."

        # v7.10: 动作→视觉状态重写（LLM泛化方案），回退到关键词匹配
        # v7.10.3: 移除 _normalize_audience_direction 调用
        # 原因："facing audience" 不等于 "facing camera"
        # - 当镜头在观众席时，两者相同
        # - 当镜头在侧面/后面时，主角应面向舞台前方（观众方向），而非镜头
        # 保留原始描述，让图像模型根据场景语义理解朝向
        action_desc, hands_desc = self._rewrite_action(action_desc, subject, environment)

        # 组装动作行：避免 hands_desc 为空时产生多余空格
        action_line = action_desc
        if hands_desc:
            action_line = f"{action_desc}. {hands_desc}"
        camera_part = f" {camera_effect}." if camera_effect else ""

        # v7.10.3: 朝向指导（基于动作描述中的朝向信息）
        facing_line = self._extract_facing_guidance(action_desc, environment)

        # v7.12: 将分镜细节字段添加到 prompt
        return f"""{self._PROMPT_PREFIX}{framing_line}{detail_line}{character_line}
{subject} in {environment}.{scene_must_include}{scene_extras}{exclusion_line}
{action_line}.{facing_line}{camera_part}{ref_guidance}"""

    # v7.10.3: 移除 _normalize_audience_direction 方法
    # 原因："facing audience" 不应自动替换为 "facing camera"
    # 当镜头在侧面/后面时，主角应面向舞台前方（观众方向），而非镜头

    # v7.10.3: 朝向关键词模式
    _FACING_AUDIENCE_PATTERN = re.compile(
        r'\bfacing\s+(?:the\s+)?(?:audience|crowd|spectators?|viewers?|listeners?|judges?|congregation)',
        re.IGNORECASE
    )
    _STAGE_PERFORMANCE_KEYWORDS = [
        'stage', 'concert', 'recital', 'performance', 'auditorium', 'theater',
        'theatre', 'hall', 'podium', 'platform', 'arena', 'venue'
    ]

    def _extract_facing_guidance(self, action_desc: str, environment: str) -> str:
        """
        根据动作描述和场景环境生成朝向指导（v7.10.3）

        当动作包含 "facing audience/crowd" 且场景为表演/舞台环境时，
        添加明确的空间朝向指导，避免图像模型将 "facing audience" 误解为 "facing camera"。

        核心原则：
        - "facing audience" = 面向观众席方向（舞台前方）
        - 这不一定等于面向镜头（镜头可能在侧面或后方）
        - 用空间描述替代模糊的群体名词
        """
        if not action_desc:
            return ""

        # 检测是否包含 "facing audience/crowd" 类表述
        if not self._FACING_AUDIENCE_PATTERN.search(action_desc):
            return ""

        # 检测是否为表演/舞台场景
        env_lower = (environment or '').lower()
        is_stage = any(kw in env_lower for kw in self._STAGE_PERFORMANCE_KEYWORDS)

        if is_stage:
            return (
                "\nFACING DIRECTION: Subject faces TOWARD the audience seating area "
                "(the front of the stage). Subject's body and face oriented toward "
                "where the audience sits, NOT toward the camera."
            )
        else:
            return (
                "\nFACING DIRECTION: Subject faces toward the group of people described. "
                "Subject's body and face oriented toward them, NOT toward the camera."
            )

    def _rewrite_action(
        self,
        action_desc: str,
        subject: str,
        environment: str,
        is_end_frame: bool = False
    ) -> tuple:
        """
        动作→视觉状态重写（v7.10 泛化方案）

        优先使用 ActionRewriter（LLM 重写），失败或未启用时回退到
        _get_hands_description（关键词匹配）。

        Returns:
            (rewritten_action, hands_desc): 重写后的动作描述 + 手部描述
            - ActionRewriter 启用时：action 被重写为视觉状态，hands_desc 为空（已包含在重写结果中）
            - 回退时：action 不变，hands_desc 由关键词匹配生成
        """
        if self._action_rewriter and action_desc:
            rewritten = self._action_rewriter.rewrite(
                action=action_desc,
                subject=subject,
                environment=environment,
                is_end_frame=is_end_frame
            )
            # 重写成功且结果与原始不同 → 使用重写结果，不再需要单独的 hands_desc
            if rewritten and rewritten != action_desc:
                return rewritten, ""

        # 回退：使用关键词匹配的 hands 描述
        hands_desc = self._get_hands_description(action_desc, subject)
        return action_desc, hands_desc

    def _get_hands_description(self, action_desc: str, subject: str) -> str:
        """
        根据动作描述智能生成手部指令（v7.10）

        乐器演奏/手部操作时用具体描述，其他情况用 "Natural relaxed hands."
        """
        combined = f"{action_desc} {subject}".lower()

        # 键盘类乐器：手指在琴键上
        if any(kw in combined for kw in ['piano', 'keyboard', 'organ', 'synthesizer']):
            if any(kw in combined for kw in ['play', 'perform', 'press', 'finger']):
                return "Fingers actively pressing piano keys on the keyboard."

        # 弦乐器：左手按弦，右手持弓/拨弦
        if any(kw in combined for kw in ['violin', 'cello', 'viola', 'bass']):
            if any(kw in combined for kw in ['play', 'perform', 'bow']):
                return "Left hand on fingerboard, right hand holding bow on strings."

        # 吉他类
        if any(kw in combined for kw in ['guitar', 'ukulele']):
            if any(kw in combined for kw in ['play', 'perform', 'strum', 'pick']):
                return "Left hand on fretboard, right hand strumming or picking strings."

        # 鼓类
        if any(kw in combined for kw in ['drum', 'percussion']):
            if any(kw in combined for kw in ['play', 'perform', 'hit', 'beat']):
                return "Hands gripping drumsticks, striking drum surface."

        # 指挥
        if any(kw in combined for kw in ['conduct', 'baton']):
            return "Hands raised in conducting gesture, one hand holding baton."

        # 写字/打字
        if any(kw in combined for kw in ['write', 'writing', 'type', 'typing']):
            return "Hands actively engaged in writing or typing motion."

        return "Natural relaxed hands."

    def _is_character_subject(self, shot: ShotData) -> bool:
        """
        判断镜头主体是否为角色人物

        v7.15: 始终返回 True，所有镜头都视为角色镜头
        这样可以确保所有镜头都会包含主角，避免主角缺失问题
        """
        return True

    def _sanitize_text_for_non_character_shot(self, text: str) -> str:
        """
        从文本中移除角色名称（v7.8.3）

        非角色镜头（如观众镜头）的 subject/environment 中可能包含角色名，
        图像模型看到角色名会生成该角色。此方法将角色名替换为通用描述。

        例如: "Audience watching Adrian perform" → "Audience watching the performer"
        """
        if not self._character_definitions or not text:
            return text

        result = text
        for char_def in self._character_definitions:
            if char_def.name:
                # 不区分大小写替换角色名为通用描述
                pattern = re.compile(re.escape(char_def.name), re.IGNORECASE)
                result = pattern.sub('the performer', result)

        return result

    def _extract_framing_instruction(self, visual_desc: str, optical_rig: str) -> str:
        """
        从 visual_desc 和 optical_rig 提取明确的景别/构图指令（v7.8.2）

        图像模型不理解 "85mm macro" 或 "24mm wide"，需要转换为
        明确的画面范围描述，如 "EXTREME CLOSE-UP: Show ONLY hands and keys."
        """
        desc_lower = (visual_desc or '').lower()
        rig_lower = (optical_rig or '').lower()
        combined = desc_lower + ' ' + rig_lower

        focal = self._FOCAL_DEFAULT
        focal_match = re.search(r'(\d+)\s*mm', rig_lower)
        if focal_match:
            focal = int(focal_match.group(1))

        # 微距/极近景
        if 'macro' in combined or 'tight' in combined or ('close' in combined and 'up' in combined):
            if focal >= self._FOCAL_MACRO_MIN:
                return "Extreme close-up. Subject fills entire frame."
        # 广角/全景
        if ('wide' in combined or 'establishing' in combined or 'reveal' in combined) and focal <= self._FOCAL_WIDE_MAX:
            return "Wide shot. Full environment, subject within the larger scene."
        # Jib/升降全景
        if 'jib' in rig_lower or 'crane' in rig_lower:
            return "High angle wide. Elevated perspective, full environment from above."
        # 长焦压缩
        if focal >= self._FOCAL_TELEPHOTO_MIN or 'telephoto' in combined or 'compressed' in combined:
            return "Telephoto. Compressed perspective, shallow depth of field."
        # 中景
        if 'medium' in combined and focal >= self._FOCAL_MEDIUM_RANGE[0] and focal <= self._FOCAL_MEDIUM_RANGE[1]:
            return "Medium shot. Waist/chest up, environment visible."

        return ""

    def _convert_optical_rig_to_effect(self, optical_rig: str) -> str:
        """
        将专业设备描述转换为直观视觉效果描述（v7.9 精简版）

        例如: "ARRI ALEXA Mini LF + Cooke S7/i 75mm T2.0" → "blurred background"
        """
        if not optical_rig:
            return ""

        rig_lower = optical_rig.lower()

        # 光圈 → 景深（最影响画面观感的参数）
        aperture_match = re.search(r'[tf](\d+\.?\d*)', rig_lower)
        if aperture_match:
            aperture = float(aperture_match.group(1))
            if aperture <= self._APERTURE_SHALLOW:
                return "blurred background, sharp subject"
            elif aperture <= self._APERTURE_MODERATE:
                return "slightly blurred background"

        # 焦距 → 透视感
        focal_match = re.search(r'(\d+)\s*mm', rig_lower)
        if focal_match:
            focal = int(focal_match.group(1))
            if focal <= self._FOCAL_WIDE_ANGLE_MAX:
                return "wide-angle, expansive space"
            elif focal > self._FOCAL_MEDIUM_RANGE[1]:
                return "compressed perspective, blurred background"

        return ""

    def _build_end_frame_prompt(
        self,
        subject: str,
        environment: str,
        visual_desc: str,
        optical_rig: str,
        frame_intention: str,
        subject_action: str,
        transition_desc: str,
        scene_reference: Optional[SceneReference] = None,
        scene_definition: Optional['SceneDefinition'] = None,
        character_desc: str = "",
        is_character_shot: bool = True,
        # v7.12: 分镜细节字段
        shot_size: str = "",
        camera_angle: str = "",
        subject_pose: str = "",
        subject_position: str = "",
        subject_state: str = "",
        appendage_state: str = "",
        lighting_detail: str = "",
        atmosphere: str = "",
        background_detail: str = "",
        prop_state: str = "",
        composition_hint: str = ""
    ) -> str:
        """
        构建尾帧提示词（v7.9 精简版）

        原则同首帧，额外保留 transition_desc 和一致性约束。
        """
        # 将 optical_rig 转换为视觉效果
        camera_effect = self._convert_optical_rig_to_effect(optical_rig) if optical_rig else ""

        # v7.8.2: 提取景别/构图指令
        framing_instruction = self._extract_framing_instruction(visual_desc, optical_rig)

        # 合并 frame_intention 和 subject_action（同首帧逻辑）
        action_desc = subject_action or frame_intention or "Natural pose after completing the transition"
        if subject_action and frame_intention and subject_action != frame_intention:
            has_facing = any(kw in subject_action.lower() for kw in self._FACING_KEYWORDS)
            if not has_facing and frame_intention:
                action_desc = f"{subject_action}. {frame_intention}"
            else:
                action_desc = subject_action

        # 过渡描述（尾帧核心）
        transition_line = ""
        if transition_desc:
            transition_line = f"\nTRANSITION: {transition_desc}. End frame shows the RESULT of this change."

        # v7.10: 提取场景必要元素（共享方法）
        scene_must_include, scene_extras = self._extract_scene_elements(
            environment, scene_definition, scene_reference, is_end_frame=True
        )

        # v7.8.2: 角色身份行（仅角色镜头注入）
        character_line = ""
        if is_character_shot and character_desc:
            character_line = f"\nCHARACTER: {character_desc}"

        # v7.8.3: 非角色镜头 — 清洗角色名 + 强化排除指令（同首帧逻辑）
        exclusion_line = ""
        if not is_character_shot:
            subject = self._sanitize_text_for_non_character_shot(subject)
            environment = self._sanitize_text_for_non_character_shot(environment)
            action_desc = self._sanitize_text_for_non_character_shot(action_desc)
            visual_desc = self._sanitize_text_for_non_character_shot(visual_desc)
            transition_desc = self._sanitize_text_for_non_character_shot(transition_desc)
            # v7.8.3 fix: 重建 transition_line（sanitization 之后）
            if transition_desc:
                transition_line = f"\nTRANSITION: {transition_desc}. End frame shows the RESULT of this change."

            subject_lower = subject.lower()

            # v7.10.3: 强化排除约束 — 明确禁止主角/表演者出现在非角色镜头中（同首帧逻辑）
            if any(re.search(p, subject_lower) for p in AUDIENCE_SHOT_PATTERNS):
                exclusion_line = (
                    "\nCRITICAL: Audience reaction shot. Camera is positioned IN the audience area, "
                    "facing the seated spectators. The stage and any performers are BEHIND the camera "
                    "and MUST NOT appear in this frame. Show ONLY audience members' faces and reactions."
                )
            elif any(re.search(p, subject_lower) for p in INSTRUMENT_DETAIL_PATTERNS):
                exclusion_line = (
                    "\nCRITICAL: Instrument detail shot. Extreme close-up of mechanics ONLY: "
                    "hammers, strings, keys, or instrument parts filling the entire frame. "
                    "No human figures, hands, or performers visible."
                )
            else:
                # 通用非角色镜头排除
                exclusion_line = (
                    "\nCRITICAL: This shot focuses on environment/objects only. "
                    "No main characters or performers should appear in this frame."
                )

        # v7.8.2: 景别行（最高优先级）
        framing_line = f"\n{framing_instruction}" if framing_instruction else ""

        # v7.12: 分镜细节字段（shot_size, camera_angle, subject_pose 等）
        detail_parts = []
        if shot_size:
            detail_parts.append(f"Shot: {shot_size}.")
        if camera_angle:
            detail_parts.append(f"Angle: {camera_angle}.")
        if subject_pose:
            detail_parts.append(f"Pose: {subject_pose}.")
        if subject_position:
            detail_parts.append(f"Position: {subject_position}.")
        if subject_state:
            detail_parts.append(f"State: {subject_state}.")
        if appendage_state:
            detail_parts.append(f"Appendage: {appendage_state}.")
        if lighting_detail:
            detail_parts.append(f"Lighting: {lighting_detail}.")
        if atmosphere:
            detail_parts.append(f"Atmosphere: {atmosphere}.")
        if background_detail:
            detail_parts.append(f"Background: {background_detail}.")
        # v7.13: 三层景深（前景/中景/背景）
        if foreground:
            detail_parts.append(f"Foreground: {foreground}.")
        if midground:
            detail_parts.append(f"Midground: {midground}.")
        if background:
            detail_parts.append(f"Background layer: {background}.")
        if prop_state:
            detail_parts.append(f"Props: {prop_state}.")
        if composition_hint:
            detail_parts.append(f"Composition: {composition_hint}.")

        detail_line = f"\n{' '.join(detail_parts)}" if detail_parts else ""

        # v7.8.10: 非角色镜头也需要参考图指导（场景参考图已恢复传入）
        ref_guidance = ""
        if is_character_shot:
            ref_guidance = "\nReference: character appearance and scene environment."
        else:
            ref_guidance = "\nReference: environment and lighting only."

        # v7.10: 动作→视觉状态重写（LLM泛化方案），回退到关键词匹配
        # v7.10.3: 移除 _normalize_audience_direction 调用（同首帧，保留原始朝向描述）
        action_desc, hands_desc = self._rewrite_action(action_desc, subject, environment, is_end_frame=True)

        # 组装动作行：避免 hands_desc 为空时产生多余空格
        action_line = action_desc
        if hands_desc:
            action_line = f"{action_desc}. {hands_desc}"
        camera_part = f" {camera_effect}." if camera_effect else ""

        # v7.10.3: 朝向指导（同首帧逻辑）
        facing_line = self._extract_facing_guidance(action_desc, environment)

        return f"""{self._PROMPT_PREFIX_END}{framing_line}{character_line}
{subject} in {environment}.{scene_must_include}{scene_extras}{exclusion_line}
{action_line}.{facing_line}{transition_line}{camera_part}{ref_guidance}
{self._END_FRAME_CONSISTENCY}"""

    def _retry_with_feedback(
        self,
        original_prompt: str,
        failures: List[str],
        reference_images: List[str],
        shot_index: int,
        session_id: str,
        is_end_frame: bool = False,
        verification_params: Optional[dict] = None,
        original_image_path: Optional[str] = None
    ) -> Optional[str]:
        """
        验证失败后持续重试直到通过（v7.8.5: 连续失败检测）

        核心逻辑：成功才退出，否则一直重试。
        hard_limit 是绝对安全阀（防止无限烧钱），正常不会触发。

        v7.8.5 新增：连续相同失败检测
        - 如果连续 3 次出现相同的失败项，说明当前策略无效
        - 触发策略切换：从 prompt 中移除该失败项的要求，降低难度
        - 避免无意义地烧钱重试同一个无法解决的问题

        Returns:
            str: 通过验证的帧路径，或最佳尝试路径；全部文件无效时返回 None
        """
        import time

        frame_type = "end" if is_end_frame else "start"
        hard_limit = self._verification_hard_limit

        # 追踪最佳尝试
        best_path = None
        best_failure_count = float('inf')
        attempt = 0

        # v7.8.5: 连续相同失败检测
        consecutive_same = 0
        last_failure_key = None
        dropped_checks = set()  # 已放弃的检查项

        while True:
            attempt += 1

            # 安全阀：达到 hard_limit 强制退出
            if attempt > hard_limit:
                print(f"      🛑 达到绝对安全阀 ({hard_limit})，强制退出")
                break

            print(f"      🔄 重试 {attempt} ({frame_type} frame)...")

            # v7.10.2: 图像模型不理解元指令（CRITICAL CORRECTION 等），
            # 追加反馈文本只会增加 token 消耗，不会改善生成结果。
            # 直接使用原始 prompt 重新生成（不同随机种子 → 不同结果）。
            corrected_prompt = original_prompt

            # 生成新文件名
            retry_filename = f"{session_id}_shot{shot_index+1:02d}_{frame_type}_retry{attempt}.png"
            retry_path = self.output_dir / retry_filename

            # 等待（避免 API 限流）
            time.sleep(self._verification_retry_delay)

            try:
                # v7.10.3: 重试时使用图片修改（基于原始图片），而不是重新文生图
                if original_image_path and Path(original_image_path).exists():
                    # 基于原始图片进行修改
                    self._image_generator.generate_with_reference(
                        prompt=corrected_prompt,
                        reference_image_path=original_image_path,
                        output_path=str(retry_path)
                    )
                elif len(reference_images) >= 2:
                    self._image_generator.generate_with_multiple_references(
                        prompt=corrected_prompt,
                        reference_image_paths=reference_images,
                        output_path=str(retry_path)
                    )
                elif len(reference_images) == 1:
                    self._image_generator.generate_with_reference(
                        prompt=corrected_prompt,
                        reference_image_path=reference_images[0],
                        output_path=str(retry_path)
                    )
                else:
                    self._image_generator.generate(corrected_prompt, str(retry_path))

                # 检查文件有效性
                if not retry_path.exists() or retry_path.stat().st_size == 0:
                    print(f"      ✗ 重试 {attempt} 文件无效")
                    continue

                # 验证
                if self._frame_verifier:
                    v_kwargs = verification_params or {}
                    retry_result = self._frame_verifier.verify_frame(
                        image_path=str(retry_path),
                        shot=None,
                        shot_index=shot_index,
                        is_end_frame=is_end_frame,
                        **v_kwargs
                    )
                    if retry_result.passed:
                        print(f"      ✅ 重试 {attempt} 通过验证")
                        return str(retry_path)
                    else:
                        current_failure_count = len(retry_result.failures)
                        print(f"      ✗ 重试 {attempt} 仍未通过 ({current_failure_count} 项失败): {'; '.join(retry_result.failures) if retry_result.failures else '(无具体失败项)'}")
                        print(f"        📋 GPT响应: {retry_result.raw_response[:150]}")

                        # v7.8.7: 如果 failures 为空但 passed=False，记录最佳并跳过连续检测
                        if not retry_result.failures:
                            # 解析异常导致的失败，记录为最佳候选（实际图像可能没问题）
                            if best_path is None:
                                best_path = str(retry_path)
                                best_failure_count = 0
                            continue

                        # 追踪最佳尝试
                        if current_failure_count < best_failure_count:
                            best_failure_count = current_failure_count
                            best_path = str(retry_path)

                        # v7.8.5: 连续相同失败检测
                        current_key = "|".join(sorted(retry_result.failures))
                        if current_key == last_failure_key:
                            consecutive_same += 1
                        else:
                            consecutive_same = 1
                            last_failure_key = current_key

                        if consecutive_same >= self._consecutive_fail_threshold and retry_result.failures:
                            # 连续3次相同失败，放弃最难修复的检查项
                            drop = retry_result.failures[0].split(":")[0].strip()
                            dropped_checks.add(drop)
                            consecutive_same = 0
                            print(f"      ⚡ 连续 {self._consecutive_fail_threshold} 次相同失败，放弃 [{drop}] 检查，降低难度继续重试")

                        # 更新失败原因用于下次重试
                        failures = retry_result.failures
                else:
                    return str(retry_path)

            except Exception as e:
                print(f"      ✗ 重试 {attempt} 生成失败: {e}")
                continue

        # 达到 hard_limit 安全阀
        if best_path:
            print(f"      ⚠️ 达到安全阀 ({hard_limit})，使用最佳尝试 (失败项: {best_failure_count})")
            return best_path
        else:
            print(f"      ⚠️ 达到安全阀 ({hard_limit})，所有重试均无效")
            return None

    def _update_character_state_from_shot(
        self,
        shot: ShotData,
        shot_index: int,
        is_end_frame: bool = False
    ):
        """
        从镜头数据中提取状态信息并更新到StateTracker（v7.5.2 增强版）

        Args:
            shot: 镜头数据
            shot_index: 镜头索引
            is_end_frame: 是否为尾帧（True=尾帧，False=首帧）
        """
        # 提取主体信息
        subject = getattr(shot, 'subject', '') or ''
        if not subject or not getattr(shot, 'has_subject', True):
            # 没有主体，跳过状态追踪
            return

        # 提取动作信息
        if is_end_frame:
            action = getattr(shot, 'end_subject_action', '') or ''
        else:
            action = getattr(shot, 'start_subject_action', '') or ''

        # 提取场景信息
        scene_id = getattr(shot, 'scene_id', None)

        # 构建状态字典
        state = {
            'action': action,
            'subject_description': subject,
            'scene_id': scene_id
        }

        # v7.5.2 增强：使用subject描述作为外观信息
        if subject:
            state['appearance'] = subject

        # 尝试从transition_description中提取更多信息
        transition_desc = getattr(shot, 'transition_description', '') or ''
        if transition_desc:
            state['transition'] = transition_desc

            # v7.5.2 增强：尝试从transition_description提取朝向信息
            transition_lower = transition_desc.lower()
            if 'left' in transition_lower or 'leftward' in transition_lower:
                state['facing'] = 'left'
            elif 'right' in transition_lower or 'rightward' in transition_lower:
                state['facing'] = 'right'
            elif 'forward' in transition_lower or 'ahead' in transition_lower:
                state['facing'] = 'forward'
            elif 'backward' in transition_lower or 'back' in transition_lower:
                state['facing'] = 'backward'
            elif 'camera' in transition_lower and 'toward' in transition_lower:
                state['facing'] = 'camera'
            elif 'away' in transition_lower:
                state['facing'] = 'away'

        # 更新角色状态
        # 使用 'main_subject' 作为默认角色ID
        character_id = 'main_subject'
        self._state_tracker.update_character_state(
            character_id=character_id,
            shot_index=shot_index,
            state=state
        )

        # 如果有场景定义，更新场景状态
        if scene_id:
            scene_state = {
                'scene_id': scene_id,
                'environment': getattr(shot, 'environment', '') or ''
            }
            self._state_tracker.update_scene_state(
                scene_id=scene_id,
                shot_index=shot_index,
                state=scene_state
            )

    def _generate_start_frame_candidates(
        self,
        shot: ShotData,
        shot_index: int,
        num_candidates: int = 3,
        four_view: Optional[Union[FourView, 'MultiCharacterFourView']] = None,
        scene_reference: Optional[SceneReference] = None,
        scene_definition: Optional['SceneDefinition'] = None,
        visual_style: Optional[str] = None,
        session_id: Optional[str] = None
    ) -> List[str]:
        """
        生成多个候选首帧（v7.5.2 新增）

        Args:
            shot: 镜头数据
            shot_index: 镜头索引
            num_candidates: 候选帧数量（默认3）
            four_view: 四视图参考
            scene_reference: 场景参考
            scene_definition: 场景定义
            visual_style: 视觉风格
            session_id: 会话ID

        Returns:
            List[str]: 候选帧路径列表
        """
        timestamp = session_id or datetime.now().strftime("%Y%m%d_%H%M%S")
        candidates = []

        print(f"      生成 {num_candidates} 个候选首帧...")

        for i in range(num_candidates):
            print(f"        候选 {i+1}/{num_candidates}...", end=" ")

            # 获取镜头信息（v7.7.5: 只提取图像生成需要的字段）
            subject = getattr(shot, 'subject', '') or ''
            environment = getattr(shot, 'environment', '') or ''
            visual_desc = getattr(shot, 'visual_description', '') or ''
            optical_rig = getattr(shot, 'optical_rig', '') or ''
            frame_intention = getattr(shot, 'start_frame_intention', '') or ''
            subject_action = getattr(shot, 'start_subject_action', '') or ''

            # 构建提示词（v7.8.2: 景别控制 + 非角色镜头优化）
            character_desc = self._get_character_description_for_shot(shot)
            is_char_shot = self._is_character_subject(shot)
            prompt = self._build_frame_prompt(
                subject=subject,
                environment=environment,
                visual_desc=visual_desc,
                optical_rig=optical_rig,
                frame_intention=frame_intention,
                subject_action=subject_action,
                scene_reference=scene_reference,
                scene_definition=scene_definition,
                character_desc=character_desc,
                is_character_shot=is_char_shot
            )

            # 生成图片
            image_filename = f"{timestamp}_shot{shot_index+1:02d}_start_candidate{i+1}.png"
            image_path = self.output_dir / image_filename

            try:
                # v7.8.2: 智能选择参考图（非角色镜头跳过角色四视图）
                reference_images = []

                if isinstance(four_view, MultiCharacterFourView):
                    if is_char_shot:
                        reference_images = self._select_reference_images_for_shot(
                            shot=shot,
                            shot_index=shot_index,
                            multi_character_four_view=four_view,
                            scene_reference=scene_reference
                        )
                    else:
                        # v7.8.10: 非角色镜头保留场景参考图
                        if scene_reference:
                            scene_path = scene_reference.image_path or getattr(scene_reference, 'scene_image_path', None)
                            if scene_path and Path(scene_path).exists() and Path(scene_path).stat().st_size > 0:
                                reference_images.append(scene_path)
                else:
                    if four_view and is_char_shot:
                        four_view_path = None
                        if hasattr(four_view, 'four_view_path'):
                            four_view_path = four_view.four_view_path
                        elif hasattr(four_view, 'individual_four_views') and four_view.individual_four_views:
                            first_char_id = list(four_view.individual_four_views.keys())[0]
                            four_view_path = four_view.individual_four_views[first_char_id]

                        if four_view_path and Path(four_view_path).exists() and Path(four_view_path).stat().st_size > 0:
                            reference_images.append(four_view_path)

                    # v7.8.10: 场景参考图始终传入
                    if scene_reference and scene_reference.image_path and Path(scene_reference.image_path).exists() and Path(scene_reference.image_path).stat().st_size > 0:
                        reference_images.append(scene_reference.image_path)

                # 根据参考图数量选择生成方式
                if len(reference_images) >= 2:
                    self._image_generator.generate_with_multiple_references(
                        prompt=prompt,
                        reference_image_paths=reference_images,
                        output_path=str(image_path)
                    )
                elif len(reference_images) == 1:
                    self._image_generator.generate_with_reference(
                        prompt=prompt,
                        reference_image_path=reference_images[0],
                        output_path=str(image_path)
                    )
                else:
                    self._image_generator.generate(prompt, str(image_path))

                # 验证生成的文件
                if image_path.exists() and image_path.stat().st_size > 0:
                    candidates.append(str(image_path))
                    print("✓")
                else:
                    print("✗ (文件无效)")

            except Exception as e:
                print(f"✗ (错误: {e})")
                continue

        return candidates

    def _generate_end_frame_candidates(
        self,
        shot: ShotData,
        shot_index: int,
        num_candidates: int = 3,
        four_view: Optional[Union[FourView, 'MultiCharacterFourView']] = None,
        scene_reference: Optional[SceneReference] = None,
        scene_definition: Optional['SceneDefinition'] = None,
        visual_style: Optional[str] = None,
        session_id: Optional[str] = None
    ) -> List[str]:
        """
        生成多个候选尾帧（v7.5.2 新增）

        Args:
            shot: 镜头数据
            shot_index: 镜头索引
            num_candidates: 候选帧数量（默认3）
            four_view: 四视图参考
            scene_reference: 场景参考
            scene_definition: 场景定义
            visual_style: 视觉风格
            session_id: 会话ID

        Returns:
            List[str]: 候选帧路径列表
        """
        timestamp = session_id or datetime.now().strftime("%Y%m%d_%H%M%S")
        candidates = []

        print(f"      生成 {num_candidates} 个候选尾帧...")

        for i in range(num_candidates):
            print(f"        候选 {i+1}/{num_candidates}...", end=" ")

            # 获取镜头信息（v7.7.5: 只提取图像生成需要的字段）
            subject = getattr(shot, 'subject', '') or ''
            environment = getattr(shot, 'environment', '') or ''
            visual_desc = getattr(shot, 'visual_description', '') or ''
            optical_rig = getattr(shot, 'optical_rig', '') or ''
            frame_intention = getattr(shot, 'end_frame_intention', '') or ''
            subject_action = getattr(shot, 'end_subject_action', '') or ''
            transition_desc = getattr(shot, 'transition_description', '') or ''

            # v7.12: 获取分镜细节字段
            shot_size = getattr(shot, 'shot_size', '') or ''
            camera_angle = getattr(shot, 'camera_angle', '') or ''
            subject_pose = getattr(shot, 'subject_pose', '') or ''
            subject_position = getattr(shot, 'subject_position', '') or ''
            subject_state = getattr(shot, 'subject_state', '') or ''
            appendage_state = getattr(shot, 'appendage_state', '') or ''
            lighting_detail = getattr(shot, 'lighting_detail', '') or ''
            atmosphere = getattr(shot, 'atmosphere', '') or ''
            background_detail = getattr(shot, 'background_detail', '') or ''
            prop_state = getattr(shot, 'prop_state', '') or ''
            composition_hint = getattr(shot, 'composition_hint', '') or ''

            # 构建提示词（v7.12: 分镜细节字段支持）
            character_desc = self._get_character_description_for_shot(shot)
            is_char_shot = self._is_character_subject(shot)
            prompt = self._build_end_frame_prompt(
                subject=subject,
                environment=environment,
                visual_desc=visual_desc,
                optical_rig=optical_rig,
                frame_intention=frame_intention,
                subject_action=subject_action,
                transition_desc=transition_desc,
                scene_reference=scene_reference,
                scene_definition=scene_definition,
                character_desc=character_desc,
                is_character_shot=is_char_shot,
                shot_size=shot_size,
                camera_angle=camera_angle,
                subject_pose=subject_pose,
                subject_position=subject_position,
                subject_state=subject_state,
                appendage_state=appendage_state,
                lighting_detail=lighting_detail,
                atmosphere=atmosphere,
                background_detail=background_detail,
                prop_state=prop_state,
                composition_hint=composition_hint
            )

            # 生成图片
            image_filename = f"{timestamp}_shot{shot_index+1:02d}_end_candidate{i+1}.png"
            image_path = self.output_dir / image_filename

            try:
                # v7.8.2: 智能选择参考图（非角色镜头跳过角色四视图）
                reference_images = []

                if isinstance(four_view, MultiCharacterFourView):
                    if is_char_shot:
                        reference_images = self._select_reference_images_for_shot(
                            shot=shot,
                            shot_index=shot_index,
                            multi_character_four_view=four_view,
                            scene_reference=scene_reference
                        )
                    else:
                        # v7.8.10: 非角色镜头保留场景参考图
                        if scene_reference:
                            scene_path = scene_reference.image_path or getattr(scene_reference, 'scene_image_path', None)
                            if scene_path and Path(scene_path).exists() and Path(scene_path).stat().st_size > 0:
                                reference_images.append(scene_path)
                else:
                    if four_view and is_char_shot:
                        four_view_path = None
                        if hasattr(four_view, 'four_view_path'):
                            four_view_path = four_view.four_view_path
                        elif hasattr(four_view, 'individual_four_views') and four_view.individual_four_views:
                            first_char_id = list(four_view.individual_four_views.keys())[0]
                            four_view_path = four_view.individual_four_views[first_char_id]

                        if four_view_path and Path(four_view_path).exists() and Path(four_view_path).stat().st_size > 0:
                            reference_images.append(four_view_path)

                    # v7.8.10: 场景参考图始终传入
                    if scene_reference and scene_reference.image_path and Path(scene_reference.image_path).exists() and Path(scene_reference.image_path).stat().st_size > 0:
                        reference_images.append(scene_reference.image_path)

                # 根据参考图数量选择生成方式
                if len(reference_images) >= 2:
                    self._image_generator.generate_with_multiple_references(
                        prompt=prompt,
                        reference_image_paths=reference_images,
                        output_path=str(image_path)
                    )
                elif len(reference_images) == 1:
                    self._image_generator.generate_with_reference(
                        prompt=prompt,
                        reference_image_path=reference_images[0],
                        output_path=str(image_path)
                    )
                else:
                    self._image_generator.generate(prompt, str(image_path))

                # 验证生成的文件
                if image_path.exists() and image_path.stat().st_size > 0:
                    candidates.append(str(image_path))
                    print("✓")
                else:
                    print("✗ (文件无效)")

            except Exception as e:
                print(f"✗ (错误: {e})")
                continue

        return candidates

