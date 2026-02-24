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
import re
import yaml
from pathlib import Path
from datetime import datetime

from ..models import Script, ShotData, FourView, SceneReference, MultiSceneReference, MultiCharacterFourView
from ..core import PromptManager, ImageGenerator
from ..interfaces import IGenerator
from ..utils import StateTracker  # v7.5.2: 状态追踪系统
from .frame_verifier import FrameVerifier, VerificationResult  # v7.8.2: 帧验证器


class CompleteFrameGenerator(IGenerator):
    """完整帧生成器 - 直接生成主体+背景的完整帧（v7.5.2 状态追踪模式）"""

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

        # v7.8.2: 帧验证器（延迟初始化，需要 LLMProvider）
        self._frame_verifier = None
        self._verification_config = self.config.get('frame_verification', {})
        self._verification_enabled = self._verification_config.get('enabled', False)
        self._verification_hard_limit = self._verification_config.get('hard_limit', 20)
        self._verification_retry_delay = self._verification_config.get('retry_delay', 2.0)

        print("  [OK] CompleteFrameGenerator initialized (v7.9 Prompt精简)")

    def init_frame_verifier(self, llm_provider) -> None:
        """
        初始化帧验证器（v7.8.2）
        由 CompleteFrameAgent 在注入 LLMProvider 后调用

        Args:
            llm_provider: ILLMProvider 实例（GPT-5.2 vision）
        """
        if self._verification_enabled:
            self._frame_verifier = FrameVerifier(llm_provider)
            print("    [OK] FrameVerifier initialized (7-check verification)")
        else:
            print("    [INFO] FrameVerifier disabled by config")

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
                        name_lower = (char_def.name or '').lower()
                        if not any(kw in name_lower for kw in ['audience', 'crowd', '观众', '群体']):
                            expected_gender = char_def.gender.upper()
                            break

        return {
            'expected_framing': expected_framing,
            'expected_subject': expected_subject,
            'required_elements': required_elements,
            'excluded_elements': excluded_elements,
            'expected_gender': expected_gender,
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
                delay = 2.0  # 2秒延迟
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
                delay = 2.0
                print(f"    ⏳ 等待 {delay} 秒以避免 API 限流...")
                time.sleep(delay)

                end_frame = self._generate_end_frame(
                    shot=shot,
                    shot_index=i,
                    four_view=four_view,
                    scene_reference=current_scene,
                    scene_definition=scene_def,
                    visual_style=visual_style,
                    session_id=session_id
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
        import os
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
            end_frame_exists = os.path.exists(previous_end_frame) and os.path.getsize(previous_end_frame) > 0 if previous_end_frame else False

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

        # 优先级2：添加角色参考图（按 characters_in_shot 顺序）
        characters_in_shot = getattr(shot, 'characters_in_shot', [])
        if characters_in_shot and multi_character_four_view:
            # 如果已经使用了上一镜尾帧，最多再添加2个角色四视图
            max_char_refs = 3 - len(reference_images)
            for char_id in characters_in_shot[:max_char_refs]:
                char_four_view_path = multi_character_four_view.get_four_view_path(char_id)
                if char_four_view_path and os.path.exists(char_four_view_path) and os.path.getsize(char_four_view_path) > 0:
                    reference_images.append(char_four_view_path)
                    print(f"    添加角色 {char_id} 的四视图: {os.path.basename(char_four_view_path)}")

        # 优先级3：如果还有空位，添加场景参考图
        if len(reference_images) < 3 and scene_reference:
            scene_path = scene_reference.image_path or getattr(scene_reference, 'scene_image_path', None)
            if scene_path and os.path.exists(scene_path) and os.path.getsize(scene_path) > 0:
                reference_images.append(scene_path)
                print(f"    添加场景参考图: {os.path.basename(scene_path)}")

        # v7.7.6 回退逻辑：如果没有角色参考图（characters_in_shot 为空或未匹配），
        # 但镜头有主体（has_subject），则添加所有角色四视图作为回退
        has_character_ref = any(
            ref != (scene_reference.image_path if scene_reference else None)
            and ref != (getattr(scene_reference, 'scene_image_path', None) if scene_reference else None)
            for ref in reference_images
        )
        if not has_character_ref and multi_character_four_view and getattr(shot, 'has_subject_in_shot', True):
            for char_id, char_path in multi_character_four_view.individual_four_views.items():
                if os.path.exists(char_path) and os.path.getsize(char_path) > 0 and len(reference_images) < 3:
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

        # 如果 characters_in_shot 为空，且镜头有主体，使用所有角色定义
        if not characters_in_shot and getattr(shot, 'has_subject_in_shot', True):
            characters_in_shot = [c.character_id for c in self._character_definitions]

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
                # v7.8.10: 跳过群体角色（audience/crowd 等），它们不是具体角色
                role_lower = (char_def.role or '').lower()
                if role_lower in ['background', 'chorus', 'extra']:
                    continue
                name_lower = (char_def.name or '').lower()
                if any(kw in name_lower for kw in ['audience', 'crowd', '观众', '群体']):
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

        Args:
            scene_reference: 场景参考（单场景或多场景）
            shot: 镜头数据
            shot_index: 镜头索引

        Returns:
            SceneReference: 该镜头对应的场景参考
        """
        if scene_reference is None:
            return None

        if isinstance(scene_reference, MultiSceneReference):
            # 优先使用 shot.scene_id 匹配
            scene_id = getattr(shot, 'scene_id', None)
            if scene_id and hasattr(scene_reference, 'get_scene_by_id'):
                scene = scene_reference.get_scene_by_id(scene_id)
                if scene:
                    return scene
            # 回退到索引匹配
            return scene_reference.get_scene_for_shot(shot_index)
        else:
            # 单场景模式，所有镜头使用同一场景
            return scene_reference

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

        # v7.7.6: 获取角色外观描述
        character_desc = self._get_character_description_for_shot(shot)

        # v7.8.2: 判断是否为角色主体镜头
        is_char_shot = self._is_character_subject(shot)
        if not is_char_shot:
            print(f"      ℹ️  非角色主体镜头 (subject: {subject[:40]}), 跳过角色注入")

        # 构建提示词（v7.8.2: 景别控制 + 非角色镜头优化）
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
                        if scene_path and Path(scene_path).exists() and Path(scene_path).stat().st_size > 0:
                            reference_images.append(scene_path)
                            print(f"      添加场景参考图: {Path(scene_path).name}")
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
                            verification_params=v_params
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
        session_id: Optional[str] = None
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

        # v7.7.6: 获取角色外观描述
        character_desc = self._get_character_description_for_shot(shot)

        # v7.8.2: 判断是否为角色主体镜头
        is_char_shot = self._is_character_subject(shot)

        # 构建尾帧提示词（v7.8.2: 景别控制 + 非角色镜头优化）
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
            is_character_shot=is_char_shot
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
                    # 使用智能选择逻辑
                    reference_images = self._select_reference_images_for_shot(
                        shot=shot,
                        shot_index=shot_index,
                        multi_character_four_view=four_view,
                        scene_reference=scene_reference
                    )
                else:
                    # v7.8.10: 非角色镜头跳过角色四视图，但保留场景参考图（环境一致性）
                    print(f"      ℹ️  非角色主体尾帧：跳过角色四视图，仅使用场景参考图")
                    if scene_reference:
                        scene_path = scene_reference.image_path or getattr(scene_reference, 'scene_image_path', None)
                        if scene_path and Path(scene_path).exists() and Path(scene_path).stat().st_size > 0:
                            reference_images.append(scene_path)
                            print(f"      添加场景参考图: {Path(scene_path).name}")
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
                            verification_params=v_params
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
        is_character_shot: bool = True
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
            has_facing = any(kw in subject_action.lower() for kw in ['facing', 'toward', 'looking at', 'turned to'])
            if not has_facing and frame_intention:
                action_desc = f"{subject_action}. {frame_intention}"
            else:
                action_desc = subject_action

        # v7.7.5.1: 从 background_elements 提取场景必要元素，按重要性分层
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
                # v7.9: 最多取 2 个 CRITICAL 元素，防止 prompt 膨胀
                scene_must_include = "\nMUST INCLUDE: " + ". ".join(critical[:2]) + "."
            if high:
                scene_extras = "\nAlso include: " + ". ".join(high[:2]) + "."
        else:
            # v7.8.8: 诊断日志 — background_elements 为空
            if scene_definition:
                print(f"      ⚠️ 场景 {getattr(scene_definition, 'scene_id', '?')} 无 background_elements（可能 JSON 解析失败）")
            if scene_reference:
                background_people = getattr(scene_reference, 'background_people', 'NONE') or 'NONE'
                if background_people.upper() != 'NONE' and background_people.strip():
                    scene_must_include = f"\nMUST INCLUDE: {background_people}."

        # v7.8.8: 安全网 — 从 environment 字段自动检测人群关键词（扩展版）
        # 如果 MUST INCLUDE 还没有覆盖人群元素，但 environment 明确提到了，自动补上
        # v7.8.9: 移除 'packed'/'seated' 单独匹配（误触发率高），改用精确短语
        if not scene_must_include or not any(kw in scene_must_include.lower() for kw in ['audience', 'crowd', 'spectator', 'people', 'viewer']):
            env_lower = environment.lower()
            crowd_keywords = {
                'audience': 'audience visible in the background',
                'crowd': 'crowd visible in the background',
                'spectator': 'spectators visible in the background',
                'congregation': 'congregation visible in the background',
                'onlooker': 'onlookers visible in the background',
                'viewer': 'viewers visible in the background',
                'listener': 'listeners visible in the background',
                'people watching': 'people watching visible in the background',
                'people seated': 'seated people visible in the background',
                'filled with people': 'people visible in the background',
                'packed audience': 'packed audience visible in the background',
                'packed crowd': 'packed crowd visible in the background',
                'seated audience': 'seated audience visible in the background',
            }
            for kw, desc in crowd_keywords.items():
                if kw in env_lower:
                    if scene_must_include:
                        scene_must_include += f" {desc}."
                    else:
                        scene_must_include = f"\nMUST INCLUDE: {desc}."
                    break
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

            if any(re.search(p, subject_lower) for p in [r'\baudience\b', r'\bcrowd\b', r'\bspectator\b', r'\bviewer\b', r'\blistener\b']):
                exclusion_line = (
                    "\nAudience reaction shot. Camera facing audience seats, "
                    "showing faces and expressions. Stage is behind the camera."
                )
            elif any(re.search(p, subject_lower) for p in [r'\bpiano interior\b', r'\bhammer\b', r'\bstring\b', r'\binstrument\b']):
                exclusion_line = (
                    "\nInstrument detail shot. Extreme close-up of mechanics only: "
                    "hammers, strings, and keys filling the frame."
                )

        # v7.8.2: 景别行（最高优先级）
        framing_line = f"\n{framing_instruction}" if framing_instruction else ""

        # v7.8.10: 非角色镜头也需要参考图指导（场景参考图已恢复传入）
        ref_guidance = ""
        if is_character_shot:
            ref_guidance = "\nReference: character appearance and scene environment."
        else:
            ref_guidance = "\nReference: environment and lighting only."

        return f"""Photorealistic cinematic photograph, 16:9, single continuous frame.{framing_line}{character_line}
{subject} in {environment}.{scene_must_include}{scene_extras}{exclusion_line}
{action_desc}. Natural relaxed hands.{f" {camera_effect}." if camera_effect else ""}{ref_guidance}"""

    def _is_character_subject(self, shot: ShotData) -> bool:
        """
        判断镜头主体是否为角色人物（v7.8.6: 优先使用 characters_in_shot）

        判断优先级：
        1. characters_in_shot 非空 → 角色镜头（最可靠，来自剧本结构化数据）
        2. characters_in_shot 为空 → 关键词兜底判断

        非角色主体示例：audience, crowd, piano interior, hammers, strings, environment
        用于决定是否传入角色参考图和注入 CHARACTER 行
        """
        # 优先级1：使用 characters_in_shot 结构化字段（最可靠）
        characters_in_shot = getattr(shot, 'characters_in_shot', []) or []
        if characters_in_shot:
            return True

        # 优先级2：characters_in_shot 为空，用关键词兜底
        subject = getattr(shot, 'subject', '') or ''
        subject_lower = subject.lower()

        # v7.9: 全部使用词边界正则，避免子串误匹配
        # 例如 'string' 误匹配 'strong'，'spectator' 误匹配 'spectacular'
        non_character_patterns = [
            r'\baudience\b', r'\bcrowd\b', r'\bspectator\b', r'\bviewer\b', r'\blistener\b',
            r'\bpiano interior\b', r'\bpiano hammers\b', r'\bpiano strings\b',
            r'\binstrument detail\b', r'\binstrument close\b',
            r'\blandscape\b', r'\bcityscape\b', r'\bskyline\b',
            r'\bempty\s+(?:room|stage|hall|street)\b',
        ]
        has_non_char_kw = any(re.search(p, subject_lower) for p in non_character_patterns)
        if has_non_char_kw:
            # 再检查 subject 中是否包含角色名（如 "Audience applauding + Adrian bowing"）
            if self._character_definitions:
                for char_def in self._character_definitions:
                    if char_def.name and re.search(r'\b' + re.escape(char_def.name.lower()) + r'\b', subject_lower):
                        return True
            return False

        # 没有非角色关键词，默认视为角色镜头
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

        focal = 50  # 默认
        focal_match = re.search(r'(\d+)\s*mm', rig_lower)
        if focal_match:
            focal = int(focal_match.group(1))

        # 微距/极近景
        if 'macro' in combined or 'tight' in combined or ('close' in combined and 'up' in combined):
            if focal >= 50:
                return "Extreme close-up. Subject fills entire frame."
        # 广角/全景
        if ('wide' in combined or 'establishing' in combined or 'reveal' in combined) and focal <= 35:
            return "Wide shot. Full environment, subject within the larger scene."
        # Jib/升降全景
        if 'jib' in rig_lower or 'crane' in rig_lower:
            return "High angle wide. Elevated perspective, full environment from above."
        # 长焦压缩
        if focal >= 100 or 'telephoto' in combined or 'compressed' in combined:
            return "Telephoto. Compressed perspective, shallow depth of field."
        # 中景
        if 'medium' in combined and focal >= 35 and focal <= 85:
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
            if aperture <= 2.0:
                return "blurred background, sharp subject"
            elif aperture <= 4.0:
                return "slightly blurred background"

        # 焦距 → 透视感
        focal_match = re.search(r'(\d+)\s*mm', rig_lower)
        if focal_match:
            focal = int(focal_match.group(1))
            if focal <= 24:
                return "wide-angle, expansive space"
            elif focal > 85:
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
        is_character_shot: bool = True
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
            has_facing = any(kw in subject_action.lower() for kw in ['facing', 'toward', 'looking at', 'turned to'])
            if not has_facing and frame_intention:
                action_desc = f"{subject_action}. {frame_intention}"
            else:
                action_desc = subject_action

        # 过渡描述（尾帧核心）
        transition_line = ""
        if transition_desc:
            transition_line = f"\nTRANSITION: {transition_desc}. End frame shows the RESULT of this change."

        # v7.7.5.1: 从 background_elements 提取场景必要元素（同首帧逻辑）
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
                # v7.9: 最多取 2 个 CRITICAL 元素，防止 prompt 膨胀
                scene_must_include = "\nMUST INCLUDE: " + ". ".join(critical[:2]) + "."
            if high:
                scene_extras = "\nAlso include: " + ". ".join(high[:2]) + "."
        else:
            # v7.8.8: 诊断日志 — background_elements 为空
            if scene_definition:
                print(f"      ⚠️ 尾帧：场景 {getattr(scene_definition, 'scene_id', '?')} 无 background_elements（可能 JSON 解析失败）")
            if scene_reference:
                background_people = getattr(scene_reference, 'background_people', 'NONE') or 'NONE'
                if background_people.upper() != 'NONE' and background_people.strip():
                    scene_must_include = f"\nMUST INCLUDE: {background_people}."

        # v7.8.8: 安全网 — 从 environment 字段自动检测人群关键词（扩展版，同首帧逻辑）
        # v7.8.9: 移除 'packed'/'seated' 单独匹配（误触发率高），改用精确短语
        if not scene_must_include or not any(kw in scene_must_include.lower() for kw in ['audience', 'crowd', 'spectator', 'people', 'viewer']):
            env_lower = environment.lower()
            crowd_keywords = {
                'audience': 'audience visible in the background',
                'crowd': 'crowd visible in the background',
                'spectator': 'spectators visible in the background',
                'congregation': 'congregation visible in the background',
                'onlooker': 'onlookers visible in the background',
                'viewer': 'viewers visible in the background',
                'listener': 'listeners visible in the background',
                'people watching': 'people watching visible in the background',
                'people seated': 'seated people visible in the background',
                'filled with people': 'people visible in the background',
                'packed audience': 'packed audience visible in the background',
                'packed crowd': 'packed crowd visible in the background',
                'seated audience': 'seated audience visible in the background',
            }
            for kw, desc in crowd_keywords.items():
                if kw in env_lower:
                    if scene_must_include:
                        scene_must_include += f" {desc}."
                    else:
                        scene_must_include = f"\nMUST INCLUDE: {desc}."
                    break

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

            if any(re.search(p, subject_lower) for p in [r'\baudience\b', r'\bcrowd\b', r'\bspectator\b', r'\bviewer\b', r'\blistener\b']):
                exclusion_line = (
                    "\nAudience reaction shot. Camera facing audience seats, "
                    "showing faces and expressions. Stage is behind the camera."
                )
            elif any(re.search(p, subject_lower) for p in [r'\bpiano interior\b', r'\bhammer\b', r'\bstring\b', r'\binstrument\b']):
                exclusion_line = (
                    "\nInstrument detail shot. Extreme close-up of mechanics only: "
                    "hammers, strings, and keys filling the frame."
                )

        # v7.8.2: 景别行（最高优先级）
        framing_line = f"\n{framing_instruction}" if framing_instruction else ""

        # v7.8.10: 非角色镜头也需要参考图指导（场景参考图已恢复传入）
        ref_guidance = ""
        if is_character_shot:
            ref_guidance = "\nReference: character appearance and scene environment."
        else:
            ref_guidance = "\nReference: environment and lighting only."

        return f"""Photorealistic cinematic photograph (end frame), 16:9, single continuous frame.{framing_line}{character_line}
{subject} in {environment}.{scene_must_include}{scene_extras}{exclusion_line}
{action_desc}.{transition_line} Natural relaxed hands.{f" {camera_effect}." if camera_effect else ""}{ref_guidance}
Same environment, lighting, and colors as start frame. Only pose and position change."""

    def _retry_with_feedback(
        self,
        original_prompt: str,
        failures: List[str],
        reference_images: List[str],
        shot_index: int,
        session_id: str,
        is_end_frame: bool = False,
        verification_params: Optional[dict] = None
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

            # 构建修正 prompt：原始 prompt + 失败反馈
            # v7.8.5: 过滤掉已放弃的检查项
            active_failures = [f for f in failures if not any(d in f for d in dropped_checks)]
            if active_failures:
                feedback = "\n".join(f"- {f}" for f in active_failures)
                corrected_prompt = (
                    f"{original_prompt}\n\n"
                    f"CRITICAL CORRECTION (attempt {attempt+1} — previous attempt failed):\n"
                    f"{feedback}\n"
                    f"You MUST fix these issues in this generation."
                )
            else:
                corrected_prompt = original_prompt

            # 生成新文件名
            retry_filename = f"{session_id}_shot{shot_index+1:02d}_{frame_type}_retry{attempt}.png"
            retry_path = self.output_dir / retry_filename

            # 等待（避免 API 限流）
            time.sleep(self._verification_retry_delay)

            try:
                if len(reference_images) >= 2:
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

                        if consecutive_same >= 3 and retry_result.failures:
                            # 连续3次相同失败，放弃最难修复的检查项
                            drop = retry_result.failures[0].split(":")[0].strip()
                            dropped_checks.add(drop)
                            consecutive_same = 0
                            print(f"      ⚡ 连续 3 次相同失败，放弃 [{drop}] 检查，降低难度继续重试")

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

            # 构建提示词（v7.8.2: 景别控制 + 非角色镜头优化）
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
                is_character_shot=is_char_shot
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

