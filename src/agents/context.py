"""
Agent 共享上下文 (v1.0)
所有 Agent 通过 AgentContext 共享数据和通信
"""
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from enum import Enum
import asyncio
import uuid
from datetime import datetime


class AgentStatus(Enum):
    """Agent 状态"""
    PENDING = "pending"
    RUNNING = "running"
    WAITING_CONFIRMATION = "waiting_confirmation"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class RerunMode(Enum):
    """重新运行模式"""
    FULL = "full"  # 完全重新运行
    INCREMENTAL = "incremental"  # 增量运行（只运行失败/需要重新生成的部分）


@dataclass
class AgentMessage:
    """Agent 间消息"""
    from_agent: str
    to_agent: str
    message_type: str  # "data", "request", "response", "event"
    data: Dict[str, Any]
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class UserFeedback:
    """用户反馈"""
    approved: bool
    feedback_text: str = ""
    regenerate_targets: List[str] = field(default_factory=list)  # 需要重新生成的 Agent 名称
    specific_changes: Dict[str, Any] = field(default_factory=dict)  # 具体修改要求


@dataclass
class AgentContext:
    """
    Agent 共享上下文

    所有 Agent 通过此上下文共享数据、通信和状态

    v7.3.4: 工作流固定为写实+电影级风格，不再需要风格选择
    """
    # 项目基本信息
    project_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    theme: str = ""
    style: str = ""
    special_requests: str = ""

    # 运行配置
    rerun_mode: RerunMode = RerunMode.FULL
    auto_approve: bool = False
    max_retry: int = 3

    # Agent 状态追踪
    agent_status: Dict[str, AgentStatus] = field(default_factory=dict)
    agent_results: Dict[str, Any] = field(default_factory=dict)
    agent_errors: Dict[str, str] = field(default_factory=dict)

    # 共享数据 - 风格（v7.3.4: 固定为写实+电影级）
    visual_style: Optional[Any] = None  # VisualStyle
    style_enforcement: str = ""
    style_manager: Optional[Any] = None  # StyleManager

    # 共享数据 - Stage 1a
    full_script: Optional[Any] = None  # FullScript
    scene_definitions: List[Any] = field(default_factory=list)  # List[SceneDefinition]
    # v7.0: 角色定义
    character_definitions: List[Any] = field(default_factory=list)  # List[CharacterDefinition]

    # 共享数据 - Stage 1b
    script: Optional[Any] = None  # Script (9 shots)

    # 共享数据 - Stage 2
    camera_rig: Optional[Any] = None  # CameraRigConfig

    # 共享数据 - Stage 3
    scene_references: Optional[Any] = None  # MultiSceneReference

    # 共享数据 - Stage 4
    subject_analysis: Optional[Any] = None  # SubjectAnalysis
    four_view: Optional[Any] = None  # FourView (单角色兼容)
    # v7.0: 多角色四视图
    multi_character_four_view: Optional[Any] = None  # MultiCharacterFourView

    # 共享数据 - Stage 5
    complete_frames: List[Any] = field(default_factory=list)  # List[CompleteFrame]

    # 共享数据 - Stage 6
    individual_videos: List[str] = field(default_factory=list)  # 视频路径列表
    final_video: Optional[Any] = None  # FinalVideo

    # 消息队列 (Agent 间通信)
    _message_queue: asyncio.Queue = field(default_factory=asyncio.Queue)

    # 事件回调
    _event_handlers: Dict[str, List[callable]] = field(default_factory=dict)

    # 用户反馈队列
    _feedback_queue: asyncio.Queue = field(default_factory=asyncio.Queue)

    def __post_init__(self):
        """初始化后自动设置写实+电影级风格"""
        from ..core.style_manager import StyleManager, VisualStyle, StyleDecision

        # 创建StyleManager并设置为写实风格
        style_manager = StyleManager()
        style_decision = StyleDecision(
            style=VisualStyle.PHOTOREALISTIC,
            confidence=1.0,
            reason="工作流固定为写实+电影级风格"
        )
        style_manager._style_decision = style_decision

        # 设置到上下文
        self.visual_style = VisualStyle.PHOTOREALISTIC
        self.style_enforcement = style_manager.get_style_enforcement_text()
        self.style_manager = style_manager

    def get_status(self, agent_name: str) -> AgentStatus:
        """获取 Agent 状态"""
        return self.agent_status.get(agent_name, AgentStatus.PENDING)

    def set_status(self, agent_name: str, status: AgentStatus):
        """设置 Agent 状态"""
        self.agent_status[agent_name] = status

    def get_result(self, agent_name: str) -> Any:
        """获取 Agent 结果"""
        return self.agent_results.get(agent_name)

    def set_result(self, agent_name: str, result: Any):
        """设置 Agent 结果"""
        self.agent_results[agent_name] = result

    def set_error(self, agent_name: str, error: str):
        """设置 Agent 错误"""
        self.agent_errors[agent_name] = error

    async def send_message(self, message: AgentMessage):
        """发送消息到队列"""
        await self._message_queue.put(message)

    async def receive_message(self, agent_name: str, timeout: float = None) -> Optional[AgentMessage]:
        """接收发给指定 Agent 的消息"""
        try:
            while True:
                if timeout:
                    message = await asyncio.wait_for(
                        self._message_queue.get(),
                        timeout=timeout
                    )
                else:
                    message = await self._message_queue.get()

                if message.to_agent == agent_name:
                    return message
                else:
                    # 不是给自己的消息，放回队列
                    await self._message_queue.put(message)
                    await asyncio.sleep(0.01)
        except asyncio.TimeoutError:
            return None

    def register_event_handler(self, event_type: str, handler: callable):
        """注册事件处理器"""
        if event_type not in self._event_handlers:
            self._event_handlers[event_type] = []
        self._event_handlers[event_type].append(handler)

    async def emit_event(self, event_type: str, data: Dict[str, Any]):
        """触发事件"""
        handlers = self._event_handlers.get(event_type, [])
        for handler in handlers:
            if asyncio.iscoroutinefunction(handler):
                await handler(data)
            else:
                handler(data)

    async def request_user_feedback(self) -> UserFeedback:
        """请求用户反馈"""
        return await self._feedback_queue.get()

    async def provide_user_feedback(self, feedback: UserFeedback):
        """提供用户反馈"""
        await self._feedback_queue.put(feedback)

    def to_summary(self) -> Dict[str, Any]:
        """生成上下文摘要"""
        return {
            "project_id": self.project_id,
            "theme": self.theme,
            "style": self.style,
            "agent_status": {k: v.value for k, v in self.agent_status.items()},
            "has_full_script": self.full_script is not None,
            "has_script": self.script is not None,
            "has_four_view": self.four_view is not None,
            "has_scene_references": self.scene_references is not None,
            "complete_frames_count": len(self.complete_frames),
            "individual_videos_count": len(self.individual_videos),
            "has_final_video": self.final_video is not None,
        }
