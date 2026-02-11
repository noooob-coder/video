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

1. COMPOSITION & PHYSICS (28%):
   ✓ Subject naturally integrated into environment
   ✓ Correct scale and perspective
   ✓ Professional cinematography framing
   ✓ 16:9 aspect ratio maintained
   ✓ Objects obey gravity (no floating items)
   ✓ Occlusion is correct (near objects block far objects)
   ✓ Reflections match reality (mirrors, water, glass)
   ✗ AVOID: Floating objects, wrong occlusion, pasted look, amateur framing, cropped edges

2. LIGHTING (23%):
   ✓ Consistent lighting between subject and environment
   ✓ Natural shadows pointing in same direction
   ✓ Appropriate ambient lighting
   ✓ Cinema-quality lighting setup
   ✗ AVOID: Mismatched lighting direction, missing shadows, flat lighting, overexposed/underexposed

3. CONSISTENCY (24%):
   ✓ If reference images exist, match them exactly
   ✓ Subject appearance matches description
   ✓ Environment matches description
   ✓ Background elements present as required
   ✗ AVOID: Wrong subject appearance, wrong environment, missing required elements

4. SUBJECT POSE & ANATOMY (15%):
   ✓ Matches the specified action/pose
   ✓ Natural and believable body position
   ✓ CRITICAL - Anatomical correctness (if human/animal visible):
     • Correct number of fingers (5 per hand, clearly visible)
     • Correct number of limbs (2 arms, 2 legs for humans)
     • Joints bend in correct directions (elbows, knees)
     • Realistic proportions (arm length, leg length)
     • Facial features are symmetrical and correctly positioned
   ✗ AVOID: Extra/missing fingers, twisted limbs, wrong proportions, asymmetric face,
            joints bending wrong way, impossible poses

5. OVERALL QUALITY (10%):
   ✓ High resolution and sharp details
   ✓ No artifacts or inconsistencies
   ✓ Photorealistic style (not anime/cartoon)
   ✓ Professional film aesthetic
   ✓ Clean, sharp edges around subject (no cutout appearance)
   ✗ AVOID: Low resolution, artifacts, blurry edges, ghosting, double outlines, cartoon style

CRITICAL CHECKS (Must pass ALL if applicable):
- [ ] Correct number of fingers (if hands visible)
- [ ] Correct number of limbs (if body visible)
- [ ] No floating objects
- [ ] No impossible physics (gravity, occlusion)
- [ ] Clean edges (no obvious cutout appearance)
- [ ] Photorealistic style

COMMON SENSE CHECK:
Before selecting, ask yourself for EACH candidate:
"Does this image violate common sense or have bizarre elements?"

Look for:
- Anatomical impossibilities (extra body parts, wrong proportions)
- Physical impossibilities (objects defying gravity, wrong shadows)
- Logical inconsistencies (indoor rain, underwater fire, etc.)
- Bizarre details (text gibberish, nonsense symbols, weird textures)
- Unnatural combinations (mismatched styles, wrong scale relationships)

If you find ANY bizarre or impossible elements, REJECT that candidate immediately
and mention the specific issue in your reasoning.

COMPARISON STRATEGY:
- If all candidates have flaws, prioritize criteria with highest weight
- A candidate with excellent composition (28%) but mediocre lighting (23%)
  is better than one with mediocre composition but excellent lighting
- Minor quality issues (10%) should not override major anatomical errors (15%)

TASK:
Look at all {len(candidate_paths)} images carefully. Compare them based on the criteria above.

STEP 1 - COMMON SENSE CHECK:
For EACH candidate, identify any bizarre or impossible elements:
- Does it violate physics or anatomy?
- Does it have nonsensical details?
- Does anything look "AI-generated wrong"?

STEP 2 - REJECT FLAWED CANDIDATES:
If ANY candidate has critical anatomical errors (wrong finger count, extra limbs)
or bizarre elements, REJECT it immediately.

STEP 3 - SELECT THE BEST:
Among the remaining candidates, select the BEST one based on the evaluation criteria.

OUTPUT FORMAT:
SELECTED: [number 1-{len(candidate_paths)}]
REASONING: [2-3 sentences explaining why this frame is the best choice, mentioning specific visual
           strengths you observed and any flaws in rejected candidates. If you rejected any
           candidates due to bizarre/impossible elements, explicitly mention what was wrong.]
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

1. TRANSITION COMPLETION (28%):
   ✓ Subject position reflects completed action
   ✓ Pose matches the end state described
   ✓ Logical continuation from start frame
   ✓ Transition is believable within 8 seconds
   ✗ AVOID: Incomplete action, wrong end pose, illogical jump, impossible 8s transition

2. CONSISTENCY WITH START FRAME (28%):
   CRITICAL - These MUST be identical to start frame:
   ✓ SAME environment layout (walls, furniture, objects)
   ✓ SAME lighting direction and color temperature
   ✓ SAME time of day (if outdoor)
   ✓ SAME weather conditions (if outdoor)
   ✓ SAME subject appearance (clothing, features, colors)

   ALLOWED to change:
   ✓ Subject position and pose
   ✓ Subject's limb positions
   ✓ Camera angle (if specified in shot)

   ✗ AVOID: Different environment, different lighting, different clothing, different time/weather

3. COMPOSITION (20%):
   ✓ Subject naturally positioned after action
   ✓ Maintains professional framing
   ✓ 16:9 aspect ratio maintained
   ✓ Objects obey gravity and physics
   ✗ AVOID: Awkward positioning, amateur framing, floating objects

4. SUBJECT POSE & ANATOMY (14%):
   ✓ Matches the specified end action/pose
   ✓ Natural and believable
   ✓ Logical result of the transition
   ✓ CRITICAL - Anatomical correctness (if human/animal visible):
     • Correct number of fingers (5 per hand)
     • Correct number of limbs (2 arms, 2 legs for humans)
     • Joints bend correctly
     • Realistic proportions
   ✗ AVOID: Extra/missing fingers, twisted limbs, wrong proportions, impossible poses

5. OVERALL QUALITY (10%):
   ✓ High resolution and sharp details
   ✓ No artifacts or inconsistencies
   ✓ Photorealistic style
   ✓ Professional film aesthetic
   ✓ Clean edges (no cutout appearance)
   ✗ AVOID: Low resolution, artifacts, blurry edges, ghosting, cartoon style

CRITICAL CHECKS (Must pass ALL if applicable):
- [ ] Environment matches start frame exactly
- [ ] Lighting matches start frame exactly
- [ ] Subject appearance matches start frame
- [ ] Correct number of fingers (if hands visible)
- [ ] Correct number of limbs (if body visible)
- [ ] Transition is achievable in 8 seconds

COMMON SENSE CHECK:
Before selecting, ask yourself for EACH candidate:
"Does this image violate common sense or have bizarre elements?"

Look for:
- Anatomical impossibilities (extra body parts, wrong proportions)
- Physical impossibilities (objects defying gravity, wrong shadows)
- Logical inconsistencies (indoor rain, underwater fire, etc.)
- Bizarre details (text gibberish, nonsense symbols, weird textures)
- Unnatural combinations (mismatched styles, wrong scale relationships)
- Inconsistencies with start frame (different time of day, different weather, etc.)

If you find ANY bizarre or impossible elements, REJECT that candidate immediately
and mention the specific issue in your reasoning.

COMPARISON STRATEGY:
- Consistency with start frame (28%) is CRITICAL - reject candidates with different environment/lighting
- If all candidates have consistency issues, select the one with LEAST differences
- Transition completion (28%) is equally important - the action must be logically completed
- Minor quality issues (10%) should not override major consistency problems (28%)

TASK:
Look at the start frame and all {len(candidate_paths)} candidate end frames carefully.

STEP 1 - COMMON SENSE CHECK:
For EACH candidate end frame, identify any bizarre or impossible elements:
- Does it violate physics or anatomy?
- Does it have nonsensical details?
- Does anything look "AI-generated wrong"?
- Does it have inconsistencies with the start frame (different environment, lighting, etc.)?

STEP 2 - REJECT FLAWED CANDIDATES:
FIRST: Reject any candidate that has different environment or lighting from start frame.
SECOND: Among remaining candidates, reject any with critical anatomical errors or bizarre elements.

STEP 3 - SELECT THE BEST:
Among the remaining candidates, select the BEST one that completes the transition logically.

OUTPUT FORMAT:
SELECTED: [number 1-{len(candidate_paths)}]
REASONING: [2-3 sentences explaining why this frame is the best choice, mentioning how it matches
           the start frame and completes the transition. If you rejected any candidates due to
           bizarre/impossible elements or inconsistencies, explicitly mention what was wrong.]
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
        解析 LLM 的选择响应（增强版，支持多种格式）

        Args:
            response: LLM 响应文本
            num_candidates: 候选帧数量

        Returns:
            tuple[int, str]: (选中的索引（0-based）, 选择理由)
        """
        import re

        lines = response.strip().split('\n')

        selected_index = None
        reasoning = ""

        # 策略1: 查找标准格式 "SELECTED:" 和 "REASONING:"
        for line in lines:
            line = line.strip()

            # 解析 SELECTED 行
            if line.startswith('SELECTED:'):
                try:
                    # 提取数字
                    selected_str = line.replace('SELECTED:', '').strip()
                    # 可能的格式: "1", "[1]", "Candidate 1", etc.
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

        # 策略2: 如果策略1失败，查找 "Candidate X" 或 "candidate X"
        if selected_index is None:
            # 查找 "Candidate 2 is the best" 或 "I select Candidate 3" 或 "选择候选2"
            patterns = [
                r'(?:Candidate|candidate)\s+(\d+)\s+(?:is|was)',  # "Candidate 2 is the best"
                r'(?:select|choose|pick)\s+(?:Candidate|candidate)\s+(\d+)',  # "I select Candidate 3"
                r'(?:选择|选中)(?:候选)?(\d+)',  # "选择候选2" 或 "选中2"
                r'(?:第)?(\d+)(?:个)?(?:候选)?(?:帧)?(?:最好|最佳)',  # "第2个候选帧最好"
            ]

            for pattern in patterns:
                match = re.search(pattern, response)
                if match:
                    selected_num = int(match.group(1))
                    if 1 <= selected_num <= num_candidates:
                        selected_index = selected_num - 1
                        self.logger.info(f"使用备用解析策略找到选择: Candidate {selected_num}")
                        break

        # 策略3: 如果还是失败，查找第一个出现的数字
        if selected_index is None:
            self.logger.warning("标准解析失败，尝试查找第一个有效数字")
            match = re.search(r'\b([1-9])\b', response)
            if match:
                selected_num = int(match.group(1))
                if 1 <= selected_num <= num_candidates:
                    selected_index = selected_num - 1
                    self.logger.warning(f"使用第一个数字作为选择: {selected_num}")

        # 策略4: 如果所有策略都失败，使用默认值
        if selected_index is None:
            self.logger.error(f"无法解析LLM响应，使用默认值（第一个候选）。响应: {response[:200]}")
            selected_index = 0
            reasoning = f"⚠️ 解析失败，默认选择第一个候选。原始响应: {response[:150]}..."

        # 如果没有找到reasoning，提取整个响应
        if not reasoning:
            reasoning = response.strip()
            # 如果响应太长，截断
            if len(reasoning) > 300:
                reasoning = reasoning[:300] + "..."

        return selected_index, reasoning
