"""
帧选择器 - 使用 GPT-5.2 从多个候选帧中选择最佳的一个

v7.5.2 新增功能
"""
import logging
from typing import List, Optional, Dict, Any
from pathlib import Path

from src.interfaces.llm_provider import ILLMProvider
from src.models import ShotData


class FrameSelector:
    """
    帧选择器 - 从多个候选帧中选择最佳的一个

    使用 GPT-5.2 进行智能选择，评估标准：
    - 构图质量
    - 光照合理性
    - 主体-环境一致性
    - 参考图匹配度
    - 整体合理性
    """

    def __init__(self, llm_provider: ILLMProvider):
        """
        初始化帧选择器

        Args:
            llm_provider: LLM 提供者（用于调用 GPT-5.2）
        """
        self.llm_provider = llm_provider
        self.logger = logging.getLogger(__name__)

    def select_best_start_frame(
        self,
        candidate_paths: List[str],
        shot: ShotData,
        shot_index: int,
        reference_info: Optional[Dict[str, Any]] = None
    ) -> tuple[str, str]:
        """
        从多个候选首帧中选择最佳的一个

        Args:
            candidate_paths: 候选帧的文件路径列表
            shot: 镜头数据
            shot_index: 镜头索引
            reference_info: 参考信息（四视图、场景参考等）

        Returns:
            tuple[str, str]: (选中的帧路径, 选择理由)
        """
        if not candidate_paths:
            raise ValueError("候选帧列表为空")

        if len(candidate_paths) == 1:
            return candidate_paths[0], "只有一个候选帧"

        self.logger.info(f"开始选择最佳首帧（共 {len(candidate_paths)} 个候选）")

        # 构建选择提示词
        prompt = self._build_start_frame_selection_prompt(
            candidate_paths, shot, shot_index, reference_info
        )

        # 调用 LLM 进行选择
        try:
            response = self.llm_provider.generate_text(
                prompt=prompt,
                system_message="You are an expert cinematographer and visual quality assessor. Your task is to select the best frame based on composition, lighting, consistency, and overall quality.",
                temperature=0.3,  # 低温度，更确定性的选择
                max_tokens=500,
                image_paths=candidate_paths  # v7.5.2: 传入图片路径
            )

            # 解析响应
            selected_index, reasoning = self._parse_selection_response(response, len(candidate_paths))

            selected_path = candidate_paths[selected_index]
            self.logger.info(f"选择了候选帧 {selected_index + 1}: {Path(selected_path).name}")
            self.logger.info(f"选择理由: {reasoning}")

            return selected_path, reasoning

        except Exception as e:
            self.logger.error(f"帧选择失败: {e}")
            self.logger.warning("回退到选择第一个候选帧")
            return candidate_paths[0], f"选择失败，使用第一个候选: {str(e)}"

    def select_best_end_frame(
        self,
        candidate_paths: List[str],
        shot: ShotData,
        shot_index: int,
        start_frame_path: str,
        reference_info: Optional[Dict[str, Any]] = None
    ) -> tuple[str, str]:
        """
        从多个候选尾帧中选择最佳的一个

        Args:
            candidate_paths: 候选帧的文件路径列表
            shot: 镜头数据
            shot_index: 镜头索引
            start_frame_path: 已选定的首帧路径
            reference_info: 参考信息（四视图、场景参考等）

        Returns:
            tuple[str, str]: (选中的帧路径, 选择理由)
        """
        if not candidate_paths:
            raise ValueError("候选帧列表为空")

        if len(candidate_paths) == 1:
            return candidate_paths[0], "只有一个候选帧"

        self.logger.info(f"开始选择最佳尾帧（共 {len(candidate_paths)} 个候选）")

        # 构建选择提示词
        prompt = self._build_end_frame_selection_prompt(
            candidate_paths, shot, shot_index, start_frame_path, reference_info
        )

        # 调用 LLM 进行选择
        try:
            response = self.llm_provider.generate_text(
                prompt=prompt,
                system_message="You are an expert cinematographer and visual quality assessor. Your task is to select the best end frame that matches the start frame and completes the transition logically.",
                temperature=0.3,
                max_tokens=500,
                image_paths=[start_frame_path] + candidate_paths  # v7.5.2: 传入首帧 + 候选尾帧
            )

            # 解析响应
            selected_index, reasoning = self._parse_selection_response(response, len(candidate_paths))

            selected_path = candidate_paths[selected_index]
            self.logger.info(f"选择了候选帧 {selected_index + 1}: {Path(selected_path).name}")
            self.logger.info(f"选择理由: {reasoning}")

            return selected_path, reasoning

        except Exception as e:
            self.logger.error(f"帧选择失败: {e}")
            self.logger.warning("回退到选择第一个候选帧")
            return candidate_paths[0], f"选择失败，使用第一个候选: {str(e)}"

    def _build_start_frame_selection_prompt(
        self,
        candidate_paths: List[str],
        shot: ShotData,
        shot_index: int,
        reference_info: Optional[Dict[str, Any]]
    ) -> str:
        """
        构建首帧选择提示词
        """
        # 提取镜头信息
        subject = getattr(shot, 'subject', '')
        environment = getattr(shot, 'environment', '')
        subject_action = getattr(shot, 'start_subject_action', '')
        visual_desc = getattr(shot, 'visual_description', '')

        # 构建参考信息描述
        reference_desc = ""
        if reference_info:
            if reference_info.get('has_four_view'):
                reference_desc += "\n- Has subject reference (four-view) for consistency"
            if reference_info.get('has_scene_reference'):
                scene_name = reference_info.get('scene_name', 'Unknown')
                reference_desc += f"\n- Has scene reference: {scene_name}"

        prompt = f"""You are evaluating {len(candidate_paths)} candidate START frames for Shot {shot_index + 1}.

You can SEE all {len(candidate_paths)} candidate images. Analyze them visually.

SHOT REQUIREMENTS:
Subject: {subject}
Environment: {environment}
Subject Action: {subject_action}
Visual Description: {visual_desc}
{reference_desc}

EVALUATION CRITERIA (in order of importance):

1. COMPOSITION (30%):
   - Subject naturally integrated into environment
   - Correct scale and perspective
   - Professional cinematography framing
   - 16:9 aspect ratio maintained

2. LIGHTING (25%):
   - Consistent lighting between subject and environment
   - Natural shadows
   - Appropriate ambient lighting
   - Cinema-quality lighting setup

3. CONSISTENCY (25%):
   - If reference images exist, match them exactly
   - Subject appearance matches description
   - Environment matches description
   - Background elements present as required

4. SUBJECT POSE (10%):
   - Matches the specified action/pose
   - Natural and believable
   - No unnatural gestures or positions

5. OVERALL QUALITY (10%):
   - High resolution and sharp details
   - No artifacts or inconsistencies
   - Photorealistic style (not anime/cartoon)
   - Professional film aesthetic

TASK:
Look at all {len(candidate_paths)} images carefully. Compare them based on the criteria above. Select the BEST one.

OUTPUT FORMAT:
SELECTED: [number 1-{len(candidate_paths)}]
REASONING: [2-3 sentences explaining why this frame is the best choice, mentioning specific visual strengths you observed]
"""
        return prompt

    def _build_end_frame_selection_prompt(
        self,
        candidate_paths: List[str],
        shot: ShotData,
        shot_index: int,
        start_frame_path: str,
        reference_info: Optional[Dict[str, Any]]
    ) -> str:
        """
        构建尾帧选择提示词
        """
        # 提取镜头信息
        subject = getattr(shot, 'subject', '')
        environment = getattr(shot, 'environment', '')
        end_subject_action = getattr(shot, 'end_subject_action', '')
        transition_desc = getattr(shot, 'transition_description', '')

        # 构建参考信息描述
        reference_desc = ""
        if reference_info:
            if reference_info.get('has_four_view'):
                reference_desc += "\n- Has subject reference (four-view) for consistency"
            if reference_info.get('has_scene_reference'):
                scene_name = reference_info.get('scene_name', 'Unknown')
                reference_desc += f"\n- Has scene reference: {scene_name}"

        prompt = f"""You are evaluating {len(candidate_paths)} candidate END frames for Shot {shot_index + 1}.

You can SEE the start frame (first image) and all {len(candidate_paths)} candidate end frames (following images). Analyze them visually.

SHOT REQUIREMENTS:
Subject: {subject}
Environment: {environment}
End Subject Action: {end_subject_action}
Transition: {transition_desc}
{reference_desc}

START FRAME:
The first image shows the selected start frame.

EVALUATION CRITERIA (in order of importance):

1. TRANSITION COMPLETION (30%):
   - Subject position reflects completed action
   - Pose matches the end state described
   - Logical continuation from start frame
   - Transition is believable within 8 seconds

2. CONSISTENCY WITH START FRAME (30%):
   - SAME environment as start frame
   - SAME lighting, colors, atmosphere
   - SAME subject appearance (clothing, features)
   - Only subject position/pose changes

3. COMPOSITION (20%):
   - Subject naturally positioned after action
   - Maintains professional framing
   - 16:9 aspect ratio maintained

4. SUBJECT POSE (10%):
   - Matches the specified end action/pose
   - Natural and believable
   - Logical result of the transition

5. OVERALL QUALITY (10%):
   - High resolution and sharp details
   - No artifacts or inconsistencies
   - Photorealistic style
   - Professional film aesthetic

TASK:
Look at the start frame and all {len(candidate_paths)} candidate end frames carefully. Compare them based on the criteria above. Select the BEST end frame that:
- Completes the transition logically
- Maintains consistency with the start frame
- Achieves the end state described

OUTPUT FORMAT:
SELECTED: [number 1-{len(candidate_paths)}]
REASONING: [2-3 sentences explaining why this frame is the best choice, mentioning specific visual strengths and how it matches the start frame]
"""
        return prompt

    def _format_candidate_list(self, candidate_paths: List[str]) -> str:
        """
        格式化候选帧列表
        """
        lines = []
        for i, path in enumerate(candidate_paths, 1):
            filename = Path(path).name
            lines.append(f"Candidate {i}: {filename}")
        return "\n".join(lines)

    def _parse_selection_response(self, response: str, num_candidates: int) -> tuple[int, str]:
        """
        解析 LLM 的选择响应

        Args:
            response: LLM 响应文本
            num_candidates: 候选帧数量

        Returns:
            tuple[int, str]: (选中的索引（0-based）, 选择理由)
        """
        lines = response.strip().split('\n')

        selected_index = 0
        reasoning = ""

        for line in lines:
            line = line.strip()

            # 解析 SELECTED 行
            if line.startswith('SELECTED:'):
                try:
                    # 提取数字
                    selected_str = line.replace('SELECTED:', '').strip()
                    # 可能的格式: "1", "[1]", "Candidate 1", etc.
                    import re
                    match = re.search(r'\d+', selected_str)
                    if match:
                        selected_num = int(match.group())
                        if 1 <= selected_num <= num_candidates:
                            selected_index = selected_num - 1  # 转换为 0-based
                except Exception as e:
                    self.logger.warning(f"解析 SELECTED 失败: {e}")

            # 解析 REASONING 行
            elif line.startswith('REASONING:'):
                reasoning = line.replace('REASONING:', '').strip()

        # 如果没有找到 reasoning，尝试提取整个响应的后半部分
        if not reasoning:
            reasoning_start = response.find('REASONING:')
            if reasoning_start != -1:
                reasoning = response[reasoning_start + len('REASONING:'):].strip()
            else:
                reasoning = "No reasoning provided"

        return selected_index, reasoning
