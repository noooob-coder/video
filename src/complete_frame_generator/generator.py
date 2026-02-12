"""
完整帧生成器 (v7.7.3)
直接生成包含主体+背景的完整首帧
根据 use_end_frame 字段智能决定是否生成尾帧
使用四视图和多场景参考确保一致性
每个镜头匹配对应的场景参考图

v7.7.3 改进（智能参考图选择 - 上一镜尾帧支持）：
- 上一镜尾帧参考：下一镜首帧可参考上一镜尾帧（满足条件时）
- 智能条件判断：同一场景 + 同样角色 + 上一镜有尾帧
- 优先级系统：上一镜尾帧（最高）> 角色四视图 > 场景参考
- 连续性增强：自动衔接镜头间的状态变化
- 详细日志：输出参考图选择原因和条件判断结果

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
import yaml
from pathlib import Path
from datetime import datetime

from ..models import Script, ShotData, FourView, SceneReference, MultiSceneReference, MultiCharacterFourView
from ..core import PromptManager, ImageGenerator
from ..interfaces import IGenerator
from ..utils import StateTracker  # v7.5.2: 状态追踪系统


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

        print("  [OK] CompleteFrameGenerator initialized (v7.7.3 上一镜尾帧参考)")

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
        end_frame_count = sum(1 for shot in shots if getattr(shot, 'use_end_frame', False))
        print(f"    Shots requiring end frames: {end_frame_count}/{total_shots}")

        # v7.7.3: 用于存储上一镜的尾帧路径（智能参考图选择）
        previous_end_frame = None
        previous_shot = None

        for i, shot in enumerate(shots):
            # 获取该镜头对应的场景参考
            current_scene = self._get_scene_for_shot(scene_reference, shot, i)
            scene_name = current_scene.scene_name if current_scene and current_scene.scene_name else "default"
            use_end_frame = getattr(shot, 'use_end_frame', False)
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
            end_frame_exists = os.path.exists(previous_end_frame) if previous_end_frame else False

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
                if char_four_view_path and os.path.exists(char_four_view_path):
                    reference_images.append(char_four_view_path)
                    print(f"    添加角色 {char_id} 的四视图: {os.path.basename(char_four_view_path)}")

        # 优先级3：如果还有空位，添加场景参考图
        if len(reference_images) < 3 and scene_reference:
            scene_path = scene_reference.image_path or getattr(scene_reference, 'scene_image_path', None)
            if scene_path and os.path.exists(scene_path):
                reference_images.append(scene_path)
                print(f"    添加场景参考图: {os.path.basename(scene_path)}")

        # 回退逻辑：如果没有角色信息，使用合并图
        if not reference_images and multi_character_four_view:
            if hasattr(multi_character_four_view, 'combined_four_view_path') and multi_character_four_view.combined_four_view_path:
                reference_images.append(multi_character_four_view.combined_four_view_path)
                print(f"    回退：使用合并四视图")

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

        # 获取镜头信息
        subject = getattr(shot, 'subject', '') or ''
        environment = getattr(shot, 'environment', '') or ''
        relationship = getattr(shot, 'subject_environment_relationship', '') or ''
        visual_desc = getattr(shot, 'visual_description', '') or ''
        optical_rig = getattr(shot, 'optical_rig', '') or ''
        tri_axis = getattr(shot, 'tri_axis_movement', '') or ''
        narrative_intent = getattr(shot, 'narrative_intent', '') or ''

        # 获取首帧特定信息
        frame_intention = getattr(shot, 'start_frame_intention', '') or ''
        subject_action = getattr(shot, 'start_subject_action', '') or ''
        camera_offset = getattr(shot, 'camera_start_offset', '') or ''

        # 构建提示词
        prompt = self._build_frame_prompt(
            subject=subject,
            environment=environment,
            relationship=relationship,
            visual_desc=visual_desc,
            optical_rig=optical_rig,
            tri_axis=tri_axis,
            narrative_intent=narrative_intent,
            frame_intention=frame_intention,
            subject_action=subject_action,
            camera_offset=camera_offset,
            four_view=four_view,
            scene_reference=scene_reference,
            scene_definition=scene_definition,
            visual_style=visual_style
        )

        # 生成图片
        image_filename = f"{timestamp}_shot{shot_index+1:02d}_start.png"
        image_path = self.output_dir / image_filename

        try:
            # v7.7.3: 智能选择参考图（支持上一镜尾帧）
            reference_images = []

            # 判断是否为多角色四视图
            if isinstance(four_view, MultiCharacterFourView):
                # 使用智能选择逻辑（v7.7.3 增强版）
                reference_images = self._select_reference_images_for_shot(
                    shot=shot,
                    shot_index=shot_index,
                    multi_character_four_view=four_view,
                    scene_reference=scene_reference,
                    previous_end_frame=previous_end_frame,
                    previous_shot=previous_shot
                )
            else:
                # 单角色或旧逻辑
                if four_view:
                    four_view_path = None
                    if hasattr(four_view, 'four_view_path'):
                        # FourView
                        four_view_path = four_view.four_view_path
                    elif hasattr(four_view, 'combined_four_view_path'):
                        # 回退到合并图
                        four_view_path = four_view.combined_four_view_path

                    if four_view_path and Path(four_view_path).exists():
                        reference_images.append(four_view_path)

                # 添加场景参考（环境一致性）
                if scene_reference and scene_reference.image_path and Path(scene_reference.image_path).exists():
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

        # 获取镜头信息
        subject = getattr(shot, 'subject', '') or ''
        environment = getattr(shot, 'environment', '') or ''
        relationship = getattr(shot, 'subject_environment_relationship', '') or ''
        visual_desc = getattr(shot, 'visual_description', '') or ''
        optical_rig = getattr(shot, 'optical_rig', '') or ''
        tri_axis = getattr(shot, 'tri_axis_movement', '') or ''
        narrative_intent = getattr(shot, 'narrative_intent', '') or ''

        # 获取尾帧特定信息
        frame_intention = getattr(shot, 'end_frame_intention', '') or ''
        subject_action = getattr(shot, 'end_subject_action', '') or ''
        transition_desc = getattr(shot, 'transition_description', '') or ''

        # 构建尾帧提示词
        prompt = self._build_end_frame_prompt(
            subject=subject,
            environment=environment,
            relationship=relationship,
            visual_desc=visual_desc,
            optical_rig=optical_rig,
            tri_axis=tri_axis,
            narrative_intent=narrative_intent,
            frame_intention=frame_intention,
            subject_action=subject_action,
            transition_desc=transition_desc,
            four_view=four_view,
            scene_reference=scene_reference,
            scene_definition=scene_definition,
            visual_style=visual_style
        )

        # 生成图片
        image_filename = f"{timestamp}_shot{shot_index+1:02d}_end.png"
        image_path = self.output_dir / image_filename

        try:
            # v7.5.2.2: 智能选择参考图
            reference_images = []

            # 判断是否为多角色四视图
            if isinstance(four_view, MultiCharacterFourView):
                # 使用智能选择逻辑
                reference_images = self._select_reference_images_for_shot(
                    shot=shot,
                    multi_character_four_view=four_view,
                    scene_reference=scene_reference
                )
            else:
                # 单角色或旧逻辑
                if four_view:
                    four_view_path = None
                    if hasattr(four_view, 'four_view_path'):
                        # FourView
                        four_view_path = four_view.four_view_path
                    elif hasattr(four_view, 'combined_four_view_path'):
                        # 回退到合并图
                        four_view_path = four_view.combined_four_view_path

                    if four_view_path and Path(four_view_path).exists():
                        reference_images.append(four_view_path)

                # 添加场景参考（环境一致性）
                if scene_reference and scene_reference.image_path and Path(scene_reference.image_path).exists():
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
        relationship: str,
        visual_desc: str,
        optical_rig: str,
        tri_axis: str,
        narrative_intent: str,
        frame_intention: str,
        subject_action: str,
        camera_offset: str,
        four_view: Optional[FourView] = None,
        scene_reference: Optional[SceneReference] = None,
        scene_definition: Optional['SceneDefinition'] = None,
        visual_style: Optional[str] = None
    ) -> str:
        """
        构建首帧提示词

        Args:
            subject: 主体描述
            environment: 环境描述
            relationship: 主体与环境关系
            visual_desc: 视觉描述
            optical_rig: 光学设备
            tri_axis: 三轴运动
            narrative_intent: 叙事意图
            frame_intention: 帧意图
            subject_action: 主体动作
            camera_offset: 相机偏移（Anti-Posed）
            four_view: 四视图参考
            scene_reference: 场景参考
            scene_definition: 场景定义（v7.5 新增，用于智能背景元素）
            visual_style: 视觉风格

        Returns:
            str: 提示词
        """
        # v7.5.2: 优化后的参考图约束（减少冗余，保持功能）
        reference_section = ""
        if four_view or scene_reference:
            reference_section = """
═══════════════════════════════════════════════════════════════
⚠️ REFERENCE IMAGES - MATCH EXACTLY
═══════════════════════════════════════════════════════════════
"""
            if four_view:
                reference_section += """
SUBJECT REFERENCE (HIGHEST PRIORITY - MUST MATCH EXACTLY):
⚠️ CRITICAL: The reference image shows the EXACT appearance you must replicate.

MANDATORY MATCHING REQUIREMENTS:
• FACE: Exact facial features, eye shape, nose, mouth, skin tone, facial structure
• HAIR: Exact hairstyle, hair color, hair length, hair texture
• CLOTHING: Exact outfit, colors, patterns, style, fit, accessories
• BODY: Exact body proportions, height, build, posture
• DETAILS: Exact jewelry, glasses, tattoos, scars, or other distinctive features

⚠️ DO NOT:
- Change facial features or expressions beyond what's specified
- Alter clothing colors, patterns, or style
- Modify hairstyle or hair color
- Change body proportions or build
- Add or remove accessories

This reference image has ABSOLUTE PRIORITY over any text descriptions.
If there's any conflict, the reference image wins.
"""
            if scene_reference:
                # 提取场景的具体描述
                scene_desc = scene_reference.environment_description if hasattr(scene_reference, 'environment_description') else ""
                scene_name = scene_reference.scene_name if hasattr(scene_reference, 'scene_name') else ""
                # v7.3: 获取背景人物设定
                background_people = getattr(scene_reference, 'background_people', 'NONE') or 'NONE'
                has_bg_people = background_people.upper() != 'NONE' and background_people.strip() != ''

                reference_section += f"""
ENVIRONMENT REFERENCE:
Scene: {scene_name} | {scene_desc}
Background People: {background_people}

Match: architecture, lighting, color palette, props, furniture.
"""
                if has_bg_people:
                    reference_section += f"Include background people: {background_people} (same density, arrangement, attire, slightly out of focus).\n"
                else:
                    reference_section += "NO background people - keep environment empty except main subject.\n"

        # v7.5.2: 优化后的背景元素约束（简化输出，保持功能）
        background_elements_section = ""
        if scene_definition and scene_definition.has_background_elements():
            from src.models import ElementImportance, ElementState

            background_elements_section = f"""
═══════════════════════════════════════════════════════════════
⚠️ BACKGROUND ELEMENTS (Scene: {scene_definition.scene_name})
═══════════════════════════════════════════════════════════════

"""
            # 按重要性输出元素
            for elem in scene_definition.background_elements:
                if elem.importance in [ElementImportance.CRITICAL, ElementImportance.HIGH]:
                    # 检查是否有状态变化
                    state_desc = elem.description
                    if elem.state_type != ElementState.STATIC and elem.state_changes:
                        # 这里暂时不处理 shot_id 状态变化，因为我们在首帧生成时不知道具体的 shot_id
                        # 状态变化主要用于尾帧生成
                        pass

                    background_elements_section += f"{elem.category.upper()} [{elem.importance.value}]: {state_desc}"
                    if elem.spatial_info:
                        background_elements_section += f" | Position: {elem.spatial_info}"
                    background_elements_section += f"\n→ {elem.reasoning}\n\n"

            background_elements_section += "Match these elements to the scene reference image.\n"

        # Anti-Posed 相机偏移说明
        camera_offset_section = ""
        if camera_offset:
            camera_offset_section = f"""
CAMERA OFFSET (Anti-Posed System):
{camera_offset}
- Apply this offset to create natural, documentary-style framing
- Avoid perfectly centered, staged-looking composition
"""

        return f"""Generate a COMPLETE CINEMATIC FRAME with subject and environment together.

═══════════════════════════════════════════════════════════════
STARTING FRAME
═══════════════════════════════════════════════════════════════

SUBJECT:
{subject}

SUBJECT ACTION/STATE:
{subject_action if subject_action else "Natural pose appropriate to the scene"}

ENVIRONMENT:
{environment}

SUBJECT-ENVIRONMENT RELATIONSHIP:
{relationship}

VISUAL DESCRIPTION:
{visual_desc}

CAMERA/OPTICAL RIG:
{optical_rig}

CAMERA MOVEMENT CONTEXT:
{tri_axis}

NARRATIVE INTENT:
{narrative_intent}

FRAME INTENTION:
{frame_intention}
{camera_offset_section}{reference_section}{background_elements_section}
═══════════════════════════════════════════════════════════════
⚠️ REQUIREMENTS
═══════════════════════════════════════════════════════════════

⚠️⚠️⚠️ STYLE: ULTRA-REALISTIC PHOTOGRAPHY ONLY (MANDATORY) ⚠️⚠️⚠️

CRITICAL: Generate ONLY photorealistic, cinema-quality imagery.
This MUST look like a professional film production still or high-end photography.

✓ REQUIRED:
- Real human photography aesthetic (like movie stills or professional photography)
- Natural skin texture with pores, fine lines, realistic complexion
- Photographic lighting (natural light, studio lighting, or cinematic lighting)
- Realistic human proportions and anatomy
- Natural hair texture and realistic hair colors
- Cinema-quality rendering (like Hollywood film production)
- Professional photography aesthetic

❌ ABSOLUTELY FORBIDDEN:
- Anime, manga, Japanese animation style
- Cartoon, illustrated, drawn appearance
- 2D animation, cel-shaded, flat rendering
- Stylized, artistic, non-photographic rendering
- Large eyes, small nose, pointed chin (anime features)
- Colorful/unnatural hair colors (pink, blue, green)
- Smooth plastic-like skin (anime skin)
- Outlined edges, comic book style
- Digital art, concept art, illustration style

COMPOSITION: Subject naturally integrated, correct scale/perspective, 16:9 ratio.

LIGHTING: Consistent between subject and environment, natural shadows, cinema-quality.

CONSISTENCY: Match reference images exactly (appearance, clothing, features, environment).

POSE: Follow Subject Action field precisely - if "hands at sides", do NOT add gestures.

QUALITY: High resolution, sharp details, professional film aesthetic, no artifacts.

OUTPUT: One high-quality photorealistic cinematic frame with subject naturally placed in environment."""

    def _build_end_frame_prompt(
        self,
        subject: str,
        environment: str,
        relationship: str,
        visual_desc: str,
        optical_rig: str,
        tri_axis: str,
        narrative_intent: str,
        frame_intention: str,
        subject_action: str,
        transition_desc: str,
        four_view: Optional[FourView] = None,
        scene_reference: Optional[SceneReference] = None,
        scene_definition: Optional['SceneDefinition'] = None,
        visual_style: Optional[str] = None
    ) -> str:
        """
        构建尾帧提示词（v7.3 智能首尾帧）

        Args:
            subject: 主体描述
            environment: 环境描述
            relationship: 主体与环境关系
            visual_desc: 视觉描述
            optical_rig: 光学设备
            tri_axis: 三轴运动
            narrative_intent: 叙事意图
            frame_intention: 尾帧意图
            subject_action: 尾帧主体动作
            transition_desc: 过渡描述（首帧到尾帧的变化）
            four_view: 四视图参考
            scene_reference: 场景参考
            scene_definition: 场景定义（v7.5 新增，用于智能背景元素）
            visual_style: 视觉风格

        Returns:
            str: 提示词
        """
        # v7.5.2: 优化后的参考图约束（尾帧版本）
        reference_section = ""
        if four_view or scene_reference:
            reference_section = """
═══════════════════════════════════════════════════════════════
⚠️ REFERENCE IMAGES - MATCH EXACTLY
═══════════════════════════════════════════════════════════════
"""
            if four_view:
                reference_section += """
SUBJECT REFERENCE (HIGHEST PRIORITY - MUST MATCH EXACTLY):
⚠️ CRITICAL: The reference image shows the EXACT appearance you must replicate.

MANDATORY MATCHING REQUIREMENTS:
• FACE: Exact facial features, eye shape, nose, mouth, skin tone, facial structure
• HAIR: Exact hairstyle, hair color, hair length, hair texture
• CLOTHING: Exact outfit, colors, patterns, style, fit, accessories
• BODY: Exact body proportions, height, build, posture
• DETAILS: Exact jewelry, glasses, tattoos, scars, or other distinctive features

⚠️ DO NOT:
- Change facial features or expressions beyond what's specified
- Alter clothing colors, patterns, or style
- Modify hairstyle or hair color
- Change body proportions or build
- Add or remove accessories

This reference image has ABSOLUTE PRIORITY over any text descriptions.
If there's any conflict, the reference image wins.
"""
            if scene_reference:
                scene_desc = scene_reference.environment_description if hasattr(scene_reference, 'environment_description') else ""
                scene_name = scene_reference.scene_name if hasattr(scene_reference, 'scene_name') else ""
                background_people = getattr(scene_reference, 'background_people', 'NONE') or 'NONE'
                has_bg_people = background_people.upper() != 'NONE' and background_people.strip() != ''

                reference_section += f"""
ENVIRONMENT REFERENCE:
Scene: {scene_name} | {scene_desc}
Background People: {background_people}

Match: architecture, lighting, color palette, props, furniture.
"""
                if has_bg_people:
                    reference_section += f"Include background people: {background_people} (same density, arrangement, attire, slightly out of focus).\n"
                else:
                    reference_section += "NO background people - keep environment empty except main subject.\n"

        # v7.5.2: 优化后的背景元素约束（尾帧版本）
        background_elements_section = ""
        if scene_definition and scene_definition.has_background_elements():
            from src.models import ElementImportance, ElementState

            background_elements_section = f"""
═══════════════════════════════════════════════════════════════
⚠️ BACKGROUND ELEMENTS (Scene: {scene_definition.scene_name})
═══════════════════════════════════════════════════════════════

"""
            # 按重要性输出元素
            for elem in scene_definition.background_elements:
                if elem.importance in [ElementImportance.CRITICAL, ElementImportance.HIGH]:
                    # 检查是否有状态变化
                    state_desc = elem.description
                    if elem.state_type != ElementState.STATIC and elem.state_changes:
                        # 尾帧可以使用状态变化信息
                        # 但这里我们暂时不处理，因为需要知道具体的 shot_id
                        pass

                    background_elements_section += f"{elem.category.upper()} [{elem.importance.value}]: {state_desc}"
                    if elem.spatial_info:
                        background_elements_section += f" | Position: {elem.spatial_info}"
                    background_elements_section += f"\n→ {elem.reasoning}\n\n"

            background_elements_section += "Match these elements to the scene reference. Keep consistent between start and end frames.\n"

        # v7.5.2: 优化后的过渡描述
        transition_section = ""
        if transition_desc:
            transition_section = f"""
═══════════════════════════════════════════════════════════════
⚠️ TRANSITION (8-second change)
═══════════════════════════════════════════════════════════════

{transition_desc}

End frame shows the RESULT of this transition.
"""

        return f"""Generate a COMPLETE CINEMATIC END FRAME with subject and environment together.

═══════════════════════════════════════════════════════════════
END FRAME (After 8-second transition)
═══════════════════════════════════════════════════════════════

SUBJECT:
{subject}

SUBJECT ACTION/STATE (END):
{subject_action if subject_action else "Natural pose after completing the transition"}
{transition_section}
ENVIRONMENT:
{environment}

SUBJECT-ENVIRONMENT RELATIONSHIP:
{relationship}

VISUAL DESCRIPTION:
{visual_desc}

CAMERA/OPTICAL RIG:
{optical_rig}

CAMERA MOVEMENT CONTEXT:
{tri_axis}

NARRATIVE INTENT:
{narrative_intent}

FRAME INTENTION (END):
{frame_intention}
{reference_section}{background_elements_section}
═══════════════════════════════════════════════════════════════
⚠️ END FRAME REQUIREMENTS
═══════════════════════════════════════════════════════════════

STYLE: Photorealistic only. NO anime/manga/cartoon/illustrated styles.

TRANSITION: Subject position/pose reflects completed action. Logical continuation from start frame.

CONSISTENCY: SAME environment, lighting, colors, atmosphere as start frame. SAME subject appearance, clothing, features. Only pose/position changes.

QUALITY: High resolution, sharp details, professional film aesthetic.

OUTPUT: One high-quality photorealistic cinematic END frame showing the completed transition."""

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

            # 获取镜头信息
            subject = getattr(shot, 'subject', '') or ''
            environment = getattr(shot, 'environment', '') or ''
            relationship = getattr(shot, 'subject_environment_relationship', '') or ''
            visual_desc = getattr(shot, 'visual_description', '') or ''
            optical_rig = getattr(shot, 'optical_rig', '') or ''
            tri_axis = getattr(shot, 'tri_axis_movement', '') or ''
            narrative_intent = getattr(shot, 'narrative_intent', '') or ''
            frame_intention = getattr(shot, 'start_frame_intention', '') or ''
            subject_action = getattr(shot, 'start_subject_action', '') or ''
            camera_offset = getattr(shot, 'camera_start_offset', '') or ''

            # 构建提示词
            prompt = self._build_frame_prompt(
                subject=subject,
                environment=environment,
                relationship=relationship,
                visual_desc=visual_desc,
                optical_rig=optical_rig,
                tri_axis=tri_axis,
                narrative_intent=narrative_intent,
                frame_intention=frame_intention,
                subject_action=subject_action,
                camera_offset=camera_offset,
                four_view=four_view,
                scene_reference=scene_reference,
                scene_definition=scene_definition,
                visual_style=visual_style
            )

            # 生成图片
            image_filename = f"{timestamp}_shot{shot_index+1:02d}_start_candidate{i+1}.png"
            image_path = self.output_dir / image_filename

            try:
                # v7.5.2.2: 智能选择参考图
                reference_images = []

                # 判断是否为多角色四视图
                if isinstance(four_view, MultiCharacterFourView):
                    # 使用智能选择逻辑
                    reference_images = self._select_reference_images_for_shot(
                        shot=shot,
                        multi_character_four_view=four_view,
                        scene_reference=scene_reference
                    )
                else:
                    # 单角色或旧逻辑
                    if four_view:
                        four_view_path = None
                        if hasattr(four_view, 'four_view_path'):
                            four_view_path = four_view.four_view_path
                        elif hasattr(four_view, 'combined_four_view_path'):
                            four_view_path = four_view.combined_four_view_path

                        if four_view_path and Path(four_view_path).exists():
                            reference_images.append(four_view_path)

                    # 添加场景参考
                    if scene_reference and scene_reference.image_path and Path(scene_reference.image_path).exists():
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

            # 获取镜头信息
            subject = getattr(shot, 'subject', '') or ''
            environment = getattr(shot, 'environment', '') or ''
            relationship = getattr(shot, 'subject_environment_relationship', '') or ''
            visual_desc = getattr(shot, 'visual_description', '') or ''
            optical_rig = getattr(shot, 'optical_rig', '') or ''
            tri_axis = getattr(shot, 'tri_axis_movement', '') or ''
            narrative_intent = getattr(shot, 'narrative_intent', '') or ''
            frame_intention = getattr(shot, 'end_frame_intention', '') or ''
            subject_action = getattr(shot, 'end_subject_action', '') or ''
            transition_desc = getattr(shot, 'transition_description', '') or ''

            # 构建提示词
            prompt = self._build_end_frame_prompt(
                subject=subject,
                environment=environment,
                relationship=relationship,
                visual_desc=visual_desc,
                optical_rig=optical_rig,
                tri_axis=tri_axis,
                narrative_intent=narrative_intent,
                frame_intention=frame_intention,
                subject_action=subject_action,
                transition_desc=transition_desc,
                four_view=four_view,
                scene_reference=scene_reference,
                scene_definition=scene_definition,
                visual_style=visual_style
            )

            # 生成图片
            image_filename = f"{timestamp}_shot{shot_index+1:02d}_end_candidate{i+1}.png"
            image_path = self.output_dir / image_filename

            try:
                # v7.5.2.2: 智能选择参考图
                reference_images = []

                # 判断是否为多角色四视图
                if isinstance(four_view, MultiCharacterFourView):
                    # 使用智能选择逻辑
                    reference_images = self._select_reference_images_for_shot(
                        shot=shot,
                        multi_character_four_view=four_view,
                        scene_reference=scene_reference
                    )
                else:
                    # 单角色或旧逻辑
                    if four_view:
                        four_view_path = None
                        if hasattr(four_view, 'four_view_path'):
                            four_view_path = four_view.four_view_path
                        elif hasattr(four_view, 'combined_four_view_path'):
                            four_view_path = four_view.combined_four_view_path

                        if four_view_path and Path(four_view_path).exists():
                            reference_images.append(four_view_path)

                    # 添加场景参考
                    if scene_reference and scene_reference.image_path and Path(scene_reference.image_path).exists():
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

