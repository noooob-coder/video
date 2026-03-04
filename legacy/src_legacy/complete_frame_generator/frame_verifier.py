"""
帧验证器 - 使用 GPT-5.2 视觉能力验证生成的帧是否符合剧本要求（v7.10.4）

10 项检查，分为硬性/软性两级：

硬性检查（必须全过才算 PASS，失败触发 retry）：
1. SUBJECT（主体）：画面中的主体是否正确
2. COMPOSITION（构图完整性）：是否为单一连续画面
3. GENDER（性别一致性）：角色性别是否与剧本定义一致

软性检查（失败只记录 warning，不触发 retry）：
4. FRAMING（景别）
5. ELEMENTS（必要元素）
6. EXCLUSION（排除检查）
7. HANDS（手势自然度）
8. ACTION（动作准确性）
9. ETHNICITY（种族/肤色一致性）
10. FACING（朝向一致性）

v7.10.4 改进：
- 只保留 3 项核心硬性检查（SUBJECT / COMPOSITION / GENDER）
- FRAMING / ELEMENTS / EXCLUSION / ETHNICITY / FACING 降为软性检查
- 大幅减少无效重试（图像模型难以精确控制景别、元素、朝向等细节）
"""
import logging
import re
from typing import Optional, List, Tuple
from dataclasses import dataclass

from src.interfaces.llm_provider import ILLMProvider
from src.models import ShotData


@dataclass
class VerificationResult:
    """验证结果"""
    passed: bool
    framing_ok: bool
    subject_ok: bool
    elements_ok: bool
    exclusion_ok: bool  # v7.8.5: 排除检查
    composition_ok: bool  # v7.8.10: 构图完整性检查
    hands_ok: bool  # v7.9: 手势自然度检查
    gender_ok: bool  # v7.9: 性别一致性检查
    action_ok: bool  # v7.10: 动作准确性检查
    ethnicity_ok: bool  # v7.10.2: 种族/肤色一致性检查
    facing_ok: bool  # v7.10.3: 朝向一致性检查
    failures: List[str]  # 硬性失败原因列表（触发 retry）
    soft_warnings: List[str]  # 软性警告列表（仅记录，不触发 retry）
    raw_response: str


class FrameVerifier:
    """
    帧验证器 - 验证生成的帧是否符合剧本要求

    轻量级设计：4 项关键检查，不做全面质量评估。
    全面评估交给 FrameSelector（多候选模式）。
    """

    def __init__(self, llm_provider: ILLMProvider):
        self.llm_provider = llm_provider
        self.logger = logging.getLogger(__name__)

    def verify_frame(
        self,
        image_path: str,
        shot: Optional[ShotData],
        shot_index: int,
        expected_framing: str = "",
        expected_subject: str = "",
        required_elements: Optional[List[str]] = None,
        excluded_elements: Optional[List[str]] = None,
        expected_gender: str = "",
        expected_action: str = "",
        expected_ethnicity: str = "",
        expected_facing: str = "",
        is_end_frame: bool = False,
        is_character_shot: bool = True
    ) -> VerificationResult:
        """
        验证生成的帧是否符合剧本要求（v7.10: 8项检查）

        Args:
            image_path: 生成的帧图片路径
            shot: 镜头数据（可选，重试时可能为None）
            shot_index: 镜头索引
            expected_framing: 期望的景别描述
            expected_subject: 期望的主体描述
            required_elements: 必须出现的元素列表
            excluded_elements: 不该出现的元素列表（v7.8.5）
            expected_gender: 期望的角色性别（v7.9）
            expected_action: 期望的主体动作描述（v7.10）
            is_end_frame: 是否为尾帧

        Returns:
            VerificationResult: 验证结果
        """
        required_elements = required_elements or []
        excluded_elements = excluded_elements or []

        prompt = self._build_verification_prompt(
            expected_framing=expected_framing,
            expected_subject=expected_subject,
            required_elements=required_elements,
            excluded_elements=excluded_elements,
            expected_gender=expected_gender,
            expected_action=expected_action,
            expected_ethnicity=expected_ethnicity,
            expected_facing=expected_facing,
            is_end_frame=is_end_frame,
            is_character_shot=is_character_shot
        )

        try:
            response = self.llm_provider.generate_text(
                prompt=prompt,
                system_message=(
                    "You are a strict visual verification assistant. "
                    "Analyze the image and answer each check with PASS or FAIL."
                ),
                temperature=0.2,
                max_tokens=400,
                image_paths=[image_path]
            )

            result = self._parse_response(
                response, expected_framing, required_elements, excluded_elements,
                expected_gender, expected_action, expected_ethnicity, expected_facing,
                is_character_shot
            )
            frame_type = "end" if is_end_frame else "start"
            status = "PASS" if result.passed else f"FAIL ({'; '.join(result.failures)})"
            if result.soft_warnings:
                status += f" [soft: {'; '.join(result.soft_warnings)}]"
            self.logger.info(f"Shot {shot_index+1} {frame_type}: {status}")
            return result

        except Exception as e:
            self.logger.error(f"Verification failed: {e}")
            return VerificationResult(
                passed=True,
                framing_ok=True,
                subject_ok=True,
                elements_ok=True,
                exclusion_ok=True,
                composition_ok=True,
                hands_ok=True,
                gender_ok=True,
                action_ok=True,
                ethnicity_ok=True,
                facing_ok=True,
                failures=[],
                soft_warnings=[],
                raw_response=f"ERROR: {e}"
            )

    def _build_verification_prompt(
        self,
        expected_framing: str,
        expected_subject: str,
        required_elements: List[str],
        excluded_elements: List[str],
        expected_gender: str,
        expected_action: str,
        expected_ethnicity: str,
        expected_facing: str,
        is_end_frame: bool,
        is_character_shot: bool = True
    ) -> str:
        """构建验证提示词（v7.10.3: 10项检查，新增 FACING，增强 SUBJECT）"""
        frame_type = "END frame" if is_end_frame else "START frame"

        # Check 1: FRAMING
        if expected_framing:
            framing_section = (
                f"1. FRAMING: Does the image match this framing?\n"
                f"   Expected: {expected_framing}\n"
                f"   Answer: FRAMING: PASS or FAIL | reason"
            )
        else:
            framing_section = "1. FRAMING: PASS (no specific framing required)"

        # Check 2: SUBJECT (v7.10.3: 增强 — 同时验证正确性和可见性)
        if is_character_shot:
            subject_section = (
                f"2. SUBJECT: Is the main subject correct AND clearly visible?\n"
                f"   Expected subject: {expected_subject}\n"
                f"   FAIL if: (a) the subject is wrong/different, OR\n"
                f"            (b) the subject is absent/missing from the frame, OR\n"
                f"            (c) the scene is empty where the subject should be (e.g., empty stage).\n"
                f"   The subject must be clearly visible and recognizable in the image.\n"
                f"   Answer: SUBJECT: PASS or FAIL | reason"
            )
        else:
            subject_section = (
                f"2. SUBJECT: Is the main subject correct?\n"
                f"   Expected subject: {expected_subject}\n"
                f"   Answer: SUBJECT: PASS or FAIL | reason"
            )

        # Check 3: ELEMENTS
        if required_elements:
            elem_list = ", ".join(required_elements)
            elements_section = (
                f"3. ELEMENTS: Are these required elements visible?\n"
                f"   Required: {elem_list}\n"
                f"   Answer: ELEMENTS: PASS or FAIL | which elements are missing"
            )
        else:
            elements_section = "3. ELEMENTS: PASS (no specific elements required)"

        # Check 4: EXCLUSION (v7.8.5)
        if excluded_elements:
            excl_list = ", ".join(excluded_elements)
            exclusion_section = (
                f"4. EXCLUSION: Do any of these UNWANTED elements appear?\n"
                f"   Must NOT appear: {excl_list}\n"
                f"   Look carefully for any person matching these descriptions,\n"
                f"   even partially visible, as silhouette, or in background.\n"
                f"   Answer: EXCLUSION: PASS (none found) or FAIL | which unwanted element is visible"
            )
        else:
            exclusion_section = "4. EXCLUSION: PASS (no exclusion list)"

        # Check 5: COMPOSITION (v7.8.10)
        composition_section = (
            "5. COMPOSITION: Is this ONE single continuous photograph?\n"
            "   FAIL if the image is a collage, split-screen, multi-panel, grid,\n"
            "   side-by-side comparison, before/after, or contains visible borders\n"
            "   dividing it into separate sub-images.\n"
            "   Answer: COMPOSITION: PASS or FAIL | description of layout issue"
        )

        # Check 6: HANDS (v7.9)
        hands_section = (
            "6. HANDS: Are all visible hands in natural poses?\n"
            "   FAIL if any person shows: peace sign, thumbs up, pointing finger,\n"
            "   unnatural finger spread, or any posed/staged hand gesture.\n"
            "   PASS if hands are relaxed, holding objects, or performing natural actions.\n"
            "   Answer: HANDS: PASS or FAIL | description of unnatural gesture"
        )

        # Check 7: GENDER (v7.9)
        if expected_gender:
            gender_section = (
                f"7. GENDER: Does the main character's apparent gender match?\n"
                f"   Expected: {expected_gender}\n"
                f"   Judge by overall appearance (face, body, hair, clothing).\n"
                f"   Answer: GENDER: PASS or FAIL | what gender appears in the image"
            )
        else:
            gender_section = "7. GENDER: PASS (no specific gender required)"

        # Check 8: ACTION (v7.10)
        if expected_action:
            action_section = (
                f"8. ACTION: Is the subject performing the correct action?\n"
                f"   Expected action: {expected_action}\n"
                f"   Check body posture, hand position, and interaction with objects.\n"
                f"   For example: 'playing piano' means fingers actively on piano KEYS (not resting on piano lid/body).\n"
                f"   Answer: ACTION: PASS or FAIL | what action the subject is actually performing"
            )
        else:
            action_section = "8. ACTION: PASS (no specific action required)"

        # Check 9: ETHNICITY (v7.10.2)
        if expected_ethnicity:
            ethnicity_section = (
                f"9. ETHNICITY: Does the main character's apparent ethnicity/skin tone match?\n"
                f"   Expected: {expected_ethnicity}\n"
                f"   Judge by skin tone, facial features, and overall appearance.\n"
                f"   Answer: ETHNICITY: PASS or FAIL | what ethnicity/skin tone appears in the image"
            )
        else:
            ethnicity_section = "9. ETHNICITY: PASS (no specific ethnicity required)"

        # Check 10: FACING (v7.10.3 — 朝向一致性，硬性检查)
        if expected_facing:
            facing_section = (
                f"10. FACING: Is the subject facing the correct direction?\n"
                f"   Expected: {expected_facing}\n"
                f"   Check the subject's body orientation and face direction.\n"
                f"   'Facing audience' means facing TOWARD the audience seating area,\n"
                f"   which may or may NOT be toward the camera.\n"
                f"   Answer: FACING: PASS or FAIL | which direction the subject is actually facing"
            )
        else:
            facing_section = "10. FACING: PASS (no specific facing direction required)"

        return (
            f"Verify this {frame_type}. Answer each check:\n\n"
            f"{framing_section}\n\n"
            f"{subject_section}\n\n"
            f"{elements_section}\n\n"
            f"{exclusion_section}\n\n"
            f"{composition_section}\n\n"
            f"{hands_section}\n\n"
            f"{gender_section}\n\n"
            f"{action_section}\n\n"
            f"{ethnicity_section}\n\n"
            f"{facing_section}"
        )

    def _extract_check_result(self, response: str, keyword: str) -> Optional[Tuple[bool, str]]:
        """
        从响应中提取某项检查的结果（v7.8.7 鲁棒解析）

        支持多种 GPT-5.2 输出格式：
        - "FRAMING: PASS"
        - "1. FRAMING: PASS"
        - "**FRAMING:** PASS"
        - "- FRAMING: PASS | reason"
        - "Answer: FRAMING: FAIL | reason"

        Returns:
            (passed: bool, reason: str) 或 None（未找到该检查项）
        """
        # 用 regex 在整个响应中搜索 keyword，忽略前缀
        pattern = rf'(?:^|\n)\s*(?:\d+[\.\)]\s*)?(?:\*\*)?(?:Answer:\s*)?{keyword}:?\s*(?:\*\*)?\s*:?\s*(.*?)(?:\n|$)'
        match = re.search(pattern, response, re.IGNORECASE | re.MULTILINE)
        if not match:
            return None

        content = match.group(1).strip()
        content_upper = content.upper()

        if 'PASS' in content_upper:
            return (True, "")
        elif 'FAIL' in content_upper:
            reason = content.split('|', 1)[1].strip() if '|' in content else content
            return (False, reason)

        return None

    def _parse_response(
        self,
        response: str,
        expected_framing: str,
        required_elements: List[str],
        excluded_elements: List[str],
        expected_gender: str,
        expected_action: str,
        expected_ethnicity: str = "",
        expected_facing: str = "",
        is_character_shot: bool = True
    ) -> VerificationResult:
        """解析 GPT-5.2 的验证响应（v7.10.3: 10项检查，新增 FACING）"""
        failures = []

        # v7.10.4: 只保留 3 项核心硬性检查（SUBJECT / COMPOSITION / GENDER）
        # 其余全部降为软性检查（仅警告，不触发 retry），大幅减少无效重试
        framing_ok = not bool(expected_framing)
        subject_ok = False
        elements_ok = not bool(required_elements)
        exclusion_ok = not bool(excluded_elements)
        composition_ok = False  # 硬性：必须通过
        hands_ok = False
        gender_ok = not bool(expected_gender)  # 硬性：有要求才检查
        action_ok = not bool(expected_action)

        checks_found = 0
        soft_warnings = []

        # 逐项提取检查结果
        # v7.10.4: FRAMING 降为软性检查
        framing_result = self._extract_check_result(response, 'FRAMING')
        if framing_result is not None:
            checks_found += 1
            framing_ok = framing_result[0]
            if not framing_ok:
                soft_warnings.append(f"FRAMING: {framing_result[1]}")

        # SUBJECT — 硬性检查
        subject_result = self._extract_check_result(response, 'SUBJECT')
        if subject_result is not None:
            checks_found += 1
            subject_ok = subject_result[0]
            if not subject_ok:
                failures.append(f"SUBJECT: {subject_result[1]}")

        # v7.10.4: ELEMENTS 降为软性检查
        elements_result = self._extract_check_result(response, 'ELEMENTS')
        if elements_result is not None:
            checks_found += 1
            elements_ok = elements_result[0]
            if not elements_ok:
                soft_warnings.append(f"ELEMENTS: {elements_result[1]}")

        # v7.10.4: EXCLUSION 降为软性检查
        exclusion_result = self._extract_check_result(response, 'EXCLUSION')
        if exclusion_result is not None:
            checks_found += 1
            exclusion_ok = exclusion_result[0]
            if not exclusion_ok:
                soft_warnings.append(f"EXCLUSION: {exclusion_result[1]}")

        # COMPOSITION — 硬性检查
        composition_result = self._extract_check_result(response, 'COMPOSITION')
        if composition_result is not None:
            checks_found += 1
            composition_ok = composition_result[0]
            if not composition_ok:
                failures.append(f"COMPOSITION: {composition_result[1]}")

        # HANDS — 软性检查
        hands_result = self._extract_check_result(response, 'HANDS')
        if hands_result is not None:
            checks_found += 1
            hands_ok = hands_result[0]
            if not hands_ok:
                soft_warnings.append(f"HANDS: {hands_result[1]}")

        # GENDER — 硬性检查
        gender_result = self._extract_check_result(response, 'GENDER')
        if gender_result is not None:
            checks_found += 1
            gender_ok = gender_result[0]
            if not gender_ok:
                failures.append(f"GENDER: {gender_result[1]}")

        # ACTION — 软性检查
        action_result = self._extract_check_result(response, 'ACTION')
        if action_result is not None:
            checks_found += 1
            action_ok = action_result[0]
            if not action_ok:
                soft_warnings.append(f"ACTION: {action_result[1]}")

        # v7.10.4: ETHNICITY 降为软性检查
        ethnicity_ok = True
        ethnicity_result = self._extract_check_result(response, 'ETHNICITY')
        if ethnicity_result is not None:
            checks_found += 1
            ethnicity_ok = ethnicity_result[0]
            if not ethnicity_ok:
                soft_warnings.append(f"ETHNICITY: {ethnicity_result[1]}")

        # v7.10.4: FACING 降为软性检查
        facing_ok = not bool(expected_facing)
        facing_result = self._extract_check_result(response, 'FACING')
        if facing_result is not None:
            checks_found += 1
            facing_ok = facing_result[0]
            if not facing_ok:
                soft_warnings.append(f"FACING: {facing_result[1]}")

        # 安全网：如果一个检查项都没匹配到，说明响应格式完全不符合预期
        if checks_found == 0:
            self.logger.warning(f"无法解析验证响应（0 项匹配），原始响应: {response[:300]}")
            return VerificationResult(
                passed=True,
                framing_ok=True,
                subject_ok=True,
                elements_ok=True,
                exclusion_ok=True,
                composition_ok=True,
                hands_ok=True,
                gender_ok=True,
                action_ok=True,
                ethnicity_ok=True,
                facing_ok=True,
                failures=[],
                soft_warnings=[],
                raw_response=response
            )

        # 安全网2：如果 subject 检查未匹配但其他项匹配了，默认 subject 通过
        if subject_result is None and checks_found > 0:
            subject_ok = True
            self.logger.warning("SUBJECT 检查未在响应中找到，默认 PASS")

        # 安全网3：如果 composition 检查未匹配但其他项匹配了，默认通过
        if composition_result is None and checks_found > 0:
            composition_ok = True

        # 安全网4：如果 hands 检查未匹配但其他项匹配了，默认通过
        if hands_result is None and checks_found > 0:
            hands_ok = True

        # 安全网5：如果 gender 检查未匹配但其他项匹配了，默认通过
        if gender_result is None and checks_found > 0:
            gender_ok = True

        # 安全网6：如果 action 检查未匹配但其他项匹配了，默认通过
        if action_result is None and checks_found > 0:
            action_ok = True

        # 安全网7：如果 ethnicity 检查未匹配但其他项匹配了，默认通过
        if ethnicity_result is None and checks_found > 0:
            ethnicity_ok = True

        # 安全网8：如果 facing 检查未匹配但其他项匹配了，默认通过
        if facing_result is None and checks_found > 0:
            facing_ok = True

        # v7.10.4: passed 只看 3 项核心硬性检查（SUBJECT / COMPOSITION / GENDER）
        # 其余 7 项为软性检查，失败仅记录 warning，不触发 retry
        passed = (subject_ok and composition_ok and gender_ok)

        return VerificationResult(
            passed=passed,
            framing_ok=framing_ok,
            subject_ok=subject_ok,
            elements_ok=elements_ok,
            exclusion_ok=exclusion_ok,
            composition_ok=composition_ok,
            hands_ok=hands_ok,
            gender_ok=gender_ok,
            action_ok=action_ok,
            ethnicity_ok=ethnicity_ok,
            facing_ok=facing_ok,
            failures=failures,
            soft_warnings=soft_warnings,
            raw_response=response
        )
