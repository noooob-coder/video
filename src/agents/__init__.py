"""
Agent 模块 (v7.0)
提供 Multi-Agent 架构支持，支持多角色四视图生成
"""
from .base import BaseAgent, ParallelAgentGroup
from .context import AgentContext, AgentStatus, AgentMessage, UserFeedback, RerunMode
from .orchestrator import Orchestrator, OrchestratorState
from .video_agents import (
    StyleDecisionAgent,
    FullScriptAgent,
    BeatBreakdownAgent,
    CameraRigAgent,
    SubjectAnalysisAgent,
    SceneGeneratorAgent,
    FourViewAgent,
    CompleteFrameAgent,
    VideoGeneratorAgent,
    VideoMergerAgent,
    ReviewAgent,
)

__all__ = [
    # 基础类
    "BaseAgent",
    "ParallelAgentGroup",
    "AgentContext",
    "AgentStatus",
    "AgentMessage",
    "UserFeedback",
    "RerunMode",
    "Orchestrator",
    "OrchestratorState",
    # 具体 Agent
    "StyleDecisionAgent",
    "FullScriptAgent",
    "BeatBreakdownAgent",
    "CameraRigAgent",
    "SubjectAnalysisAgent",
    "SceneGeneratorAgent",
    "FourViewAgent",
    "CompleteFrameAgent",
    "VideoGeneratorAgent",
    "VideoMergerAgent",
    "ReviewAgent",
]


def create_default_pipeline():
    """
    创建默认的视频生成流水线 (v7.0)

    流水线支持多角色四视图生成：
    - FullScriptAgent 生成角色定义
    - FourViewAgent 为每个角色生成四视图

    Returns:
        list: Agent 类列表，支持并行执行
    """
    return [
        # Stage 0: 风格决策
        StyleDecisionAgent,

        # Stage 1a: 完整剧本 + 场景定义 + 角色定义
        FullScriptAgent,

        # Stage 1b: 节拍拆解
        BeatBreakdownAgent,

        # Stage 2: 摄影器材选择
        CameraRigAgent,

        # Stage 3 + 4 (并行): 场景参考 + 多角色四视图
        [SceneGeneratorAgent, FourViewAgent],

        # Stage 5: 完整帧生成
        CompleteFrameAgent,

        # Stage 6a: 视频生成
        VideoGeneratorAgent,

        # Stage 6b: 视频合并
        VideoMergerAgent,
    ]


async def run_video_generation(
    theme: str,
    style: str = "",
    special_requests: str = "",
    auto_approve: bool = False
) -> AgentContext:
    """
    运行视频生成流水线

    Args:
        theme: 主题
        style: 风格
        special_requests: 特殊要求
        auto_approve: 是否自动批准

    Returns:
        AgentContext: 包含所有结果的上下文
    """
    orchestrator = Orchestrator()
    orchestrator.set_pipeline(create_default_pipeline())

    return await orchestrator.run(
        theme=theme,
        style=style,
        special_requests=special_requests,
        auto_approve=auto_approve
    )
