"""
基于RAG的运镜审核器

使用语义相似度而非格式匹配来判断审核结果
"""
from typing import Tuple, List
from .base_rag_reviewer import BaseRAGReviewer
from ..models import CameraTransition, ReviewStatus, KeyframeSequence, Script


class RAGCameraReviewer(BaseRAGReviewer):
    """基于RAG的运镜审核器"""

    def __init__(self, config_path: str = None, llm_provider=None):
        """初始化审核器"""
        super().__init__("camera_reviewer", llm_provider)

    def _get_approved_examples(self) -> List[str]:
        """获取正面示例"""
        return [
            "APPROVED",
            "运镜方式审核通过",
            "Camera movement approved",
            "结论：通过",
            "运镜合理",
            "运镜与场景匹配",
            "情绪表达恰当",
            "技术可行",
            "运镜效果好",
            "Camera movement is reasonable",
            "Matches scene well",
            "Emotional expression appropriate",
            "Technically feasible",
            "Good camera effect",
            "Smooth transition",
            "Natural movement",
            "Suitable for scene",
            "Professional quality",
            "合理的运镜选择",
            "符合情感表达",
            "过渡自然"
        ]

    def _get_rejected_examples(self) -> List[str]:
        """获取负面示例"""
        return [
            "REJECTED",
            "运镜方式审核未通过",
            "Camera movement rejected",
            "结论：不通过",
            "运镜不合理",
            "运镜与场景不匹配",
            "情绪表达不当",
            "技术不可行",
            "运镜效果差",
            "Camera movement unreasonable",
            "Doesn't match scene",
            "Inappropriate emotional expression",
            "Technically infeasible",
            "Poor camera effect",
            "Abrupt transition",
            "Unnatural movement",
            "Unsuitable for scene",
            "Low quality",
            "不合适的运镜",
            "情感表达错误",
            "过渡生硬",
            "建议修改"
        ]

    def _get_approved_message(self) -> str:
        """获取审核通过消息"""
        return "运镜方式审核通过"

    def review(self, camera_transition: CameraTransition) -> Tuple[ReviewStatus, str]:
        """审核单个运镜过渡（统一接口）"""
        system_prompt = """You are a professional film camera movement reviewer. Please review whether the camera movements are reasonable.

Review Standards:
1. Camera movement and scene matching
2. Whether emotional expression is appropriate
3. Technical feasibility

Please provide review results:
- If approved, reply only "APPROVED"
- If rejected, reply "REJECTED: [specific reason]"
"""

        review_content = f"""运镜过渡信息：

起始关键帧索引：{camera_transition.from_keyframe_index}
目标关键帧索引：{camera_transition.to_keyframe_index}

Selected Camera Movement: {camera_transition.camera_movement.name}
Camera Movement Prompt: {camera_transition.camera_movement.prompt}

Please review whether this camera movement is reasonable."""

        from langchain_core.messages import SystemMessage, HumanMessage
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=review_content)
        ]

        response = self._llm_provider.invoke(messages)
        return self._parse_result_with_rag(response)

    def review_transitions(
        self,
        script: Script,
        keyframe_sequence: KeyframeSequence,
        transitions: List[CameraTransition]
    ) -> Tuple[ReviewStatus, str]:
        """审核运镜过渡序列（加强版 - 包含物理连续性检查）"""
        system_prompt = """You are a professional film director and camera movement guide responsible for reviewing the professionalism and continuity of camera movement sequences.

## Professional Review Standards:

### 1. Physical Continuity (Core Standard)
- Camera movements must comply with physical laws and camera motion limitations
- Camera movement amplitude within 5 seconds should be reasonable (avoid excessively dramatic movements)
- Camera position changes should be natural (no teleporting)
- Focal length and angle changes should be smooth

### 2. Camera Movement and Scene Matching
- Camera movement style should match scene content and emotional needs
- Static scenes avoid excessive dynamic camera movements
- Action scenes need appropriate following or tracking

### 3. Visual Continuity
- 相邻运镜要有逻辑关系（避免风格突变）
- 运镜强度要有节奏感（强弱搭配）
- 避免连续使用相同类型的运镜

### 4. 电影语言规范
- 遵循180度轴线规则
- 运镜要服务于叙事，不能炫技
- 保持观众的空间方向感

### 5. 技术可行性
- 运镜在5秒内能够完成
- 不违反摄像机物理限制
- 考虑实际拍摄的可操作性

## 常见问题：
❌ 错误：静态对话场景使用剧烈的环绕运镜
❌ 错误：连续多个片段都使用推镜头
❌ 错误：5秒内完成180度大幅度旋转
❌ 错误：从地面视角突然跳到鸟瞰视角
✅ 正确：对话场景使用微妙的推拉或静态
✅ 正确：运镜类型有变化和节奏
✅ 正确：运镜幅度适中，符合时间限制

Please provide review results:
- If approved, reply only "APPROVED"
- If rejected, reply "REJECTED: [specific problems and improvement suggestions]"
"""

        # 准备审核内容
        review_content = f"Script Theme: {script.theme}\n\n"
        review_content += "Camera Transition Sequence Review:\n\n"

        keyframes = keyframe_sequence.keyframes

        for idx, transition in enumerate(transitions):
            # 安全检查索引范围
            if (transition.from_keyframe_index >= len(keyframes) or 
                transition.to_keyframe_index >= len(keyframes) or
                transition.from_keyframe_index < 0 or 
                transition.to_keyframe_index < 0):
                print(f"⚠️ 过渡{idx}索引越界: from={transition.from_keyframe_index}, to={transition.to_keyframe_index}, keyframes_len={len(keyframes)}")
                continue
                
            from_kf = keyframes[transition.from_keyframe_index]
            to_kf = keyframes[transition.to_keyframe_index]

            review_content += f"=== Camera Transition {idx+1} ===\n"
            review_content += f"Starting Scene: {from_kf.scene_description}\n"
            review_content += f"Target Scene: {to_kf.scene_description}\n"
            review_content += f"选择运镜：{transition.camera_movement.name}\n"
            review_content += f"运镜描述：{transition.camera_movement.prompt}\n"
            review_content += f"预期时长：5秒\n\n"

        # 添加整体序列分析
        review_content += "=== 整体序列分析 ===\n"
        movement_types = [t.camera_movement.name.split(' - ')[0] for t in transitions]
        review_content += f"运镜类型序列：{' → '.join(movement_types)}\n"
        review_content += f"总片段数：{len(transitions)}\n\n"
        review_content += "请重点检查物理连续性和运镜合理性。"

        from langchain_core.messages import SystemMessage, HumanMessage
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=review_content)
        ]

        response = self._llm_provider.invoke(messages)
        return self._parse_result_with_rag(response)

    def review_single_transition(
        self,
        transition: CameraTransition,
        from_scene: str,
        to_scene: str,
        script_theme: str
    ) -> Tuple[ReviewStatus, str]:
        """审核单个运镜过渡"""
        system_prompt = """You are a professional film camera movement reviewer. Please review whether the camera movements are reasonable.

Review Standards:
1. Camera movement and scene matching
2. Whether emotional expression is appropriate
3. Technical feasibility

Please provide review results:
- If approved, reply only "APPROVED"
- If rejected, reply "REJECTED: [specific reason]"
"""

        review_content = f"""Script Theme: {script_theme}

Starting Scene: {from_scene}
Target Scene: {to_scene}

Selected Camera Movement: {transition.camera_movement.name}
Camera Movement Prompt: {transition.camera_movement.prompt}

Please review whether this camera movement is reasonable."""

        from langchain_core.messages import SystemMessage, HumanMessage
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=review_content)
        ]

        response = self._llm_provider.invoke(messages)
        return self._parse_result_with_rag(response)

    def _extract_rejection_reason(self, response: str) -> str:
        """提取拒绝原因"""
        # 尝试从响应中提取具体原因
        if ":" in response:
            parts = response.split(":", 1)
            if len(parts) > 1:
                reason = parts[1].strip()
                if reason:
                    return reason
        
        # 根据关键词推断原因
        response_lower = response.lower()
        if "match" in response_lower or "匹配" in response:
            return "运镜与场景不匹配"
        elif "emotion" in response_lower or "情绪" in response or "情感" in response:
            return "情绪表达不当"
        elif "technical" in response_lower or "技术" in response:
            return "技术实现问题"
        elif "transition" in response_lower or "过渡" in response:
            return "过渡效果不佳"
        else:
            return f"运镜审核未通过: {response[:50]}..."