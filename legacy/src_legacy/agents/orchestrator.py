"""
Agent 编排器 (v1.0)
负责协调所有 Agent 的执行顺序、用户确认和回退机制
"""
from typing import Any, Dict, List, Optional, Type
import logging
import asyncio
from datetime import datetime
from enum import Enum

from .base import BaseAgent, ParallelAgentGroup
from .context import AgentContext, AgentStatus, UserFeedback, RerunMode

logger = logging.getLogger(__name__)


class OrchestratorState(Enum):
    """编排器状态"""
    IDLE = "idle"
    RUNNING = "running"
    PAUSED = "paused"
    WAITING_FEEDBACK = "waiting_feedback"
    COMPLETED = "completed"
    FAILED = "failed"


class Orchestrator:
    """
    Agent 编排器

    负责：
    1. 按顺序/并行执行 Agent
    2. 处理用户确认和反馈
    3. 支持回退到指定 Agent 重新执行
    4. 实时进度报告
    """

    def __init__(self):
        self.ctx: Optional[AgentContext] = None
        self.state = OrchestratorState.IDLE
        self._agent_registry: Dict[str, Type[BaseAgent]] = {}
        self._pipeline: List[Any] = []  # Agent 类或 ParallelAgentGroup
        self._current_index: int = 0
        self._event_handlers: Dict[str, List[callable]] = {}

    def register_agent(self, agent_cls: Type[BaseAgent]):
        """注册 Agent 类"""
        self._agent_registry[agent_cls.name] = agent_cls
        logger.debug(f"注册 Agent: {agent_cls.name}")

    def set_pipeline(self, pipeline: List[Any]):
        """
        设置执行流水线

        Args:
            pipeline: Agent 类列表，支持嵌套列表表示并行执行
                     例如: [AgentA, [AgentB, AgentC], AgentD]
                     表示 A 先执行，然后 B 和 C 并行，最后 D
        """
        self._pipeline = pipeline

    def on(self, event: str, handler: callable):
        """注册事件处理器"""
        if event not in self._event_handlers:
            self._event_handlers[event] = []
        self._event_handlers[event].append(handler)

    async def _emit(self, event: str, data: Dict[str, Any]):
        """触发事件"""
        handlers = self._event_handlers.get(event, [])
        for handler in handlers:
            if asyncio.iscoroutinefunction(handler):
                await handler(data)
            else:
                handler(data)

    async def run(
        self,
        theme: str,
        style: str = "",
        special_requests: str = "",
        auto_approve: bool = False
    ) -> AgentContext:
        """
        执行完整流水线

        Args:
            theme: 主题
            style: 风格
            special_requests: 特殊要求
            auto_approve: 是否自动批准（跳过用户确认）

        Returns:
            AgentContext: 包含所有结果的上下文
        """
        # 初始化上下文
        self.ctx = AgentContext(
            theme=theme,
            style=style,
            special_requests=special_requests,
            auto_approve=auto_approve
        )

        # 注册上下文事件处理器
        self._setup_context_events()

        self.state = OrchestratorState.RUNNING
        self._current_index = 0

        await self._emit("pipeline_started", {
            "project_id": self.ctx.project_id,
            "theme": theme,
            "total_stages": len(self._pipeline)
        })

        print(f"\n{'='*60}")
        print(f"🎬 开始视频生成流水线")
        print(f"   项目ID: {self.ctx.project_id}")
        print(f"   主题: {theme}")
        print(f"{'='*60}\n")

        try:
            await self._execute_pipeline()
            self.state = OrchestratorState.COMPLETED

            await self._emit("pipeline_completed", {
                "project_id": self.ctx.project_id,
                "summary": self.ctx.to_summary()
            })

            print(f"\n{'='*60}")
            print(f"✅ 视频生成完成!")
            print(f"{'='*60}\n")

        except Exception as e:
            self.state = OrchestratorState.FAILED
            await self._emit("pipeline_failed", {
                "project_id": self.ctx.project_id,
                "error": str(e)
            })
            logger.error(f"流水线执行失败: {e}")
            raise

        return self.ctx

    async def _execute_pipeline(self):
        """执行流水线"""
        while self._current_index < len(self._pipeline):
            stage = self._pipeline[self._current_index]

            await self._emit("stage_started", {
                "index": self._current_index,
                "total": len(self._pipeline)
            })

            if isinstance(stage, list):
                # 并行执行
                await self._execute_parallel(stage)
            else:
                # 顺序执行
                await self._execute_single(stage)

            self._current_index += 1

    async def _execute_single(self, agent_cls: Type[BaseAgent]):
        """执行单个 Agent"""
        agent = agent_cls(self.ctx)

        print(f"\n🤖 [{self._current_index + 1}/{len(self._pipeline)}] {agent.name}")
        print(f"   {agent.description}")
        print(f"   {'-'*50}")

        await agent.execute()

        # 如果需要确认且非自动批准
        if agent.requires_confirmation and not self.ctx.auto_approve:
            await self._handle_confirmation(agent)

    async def _execute_parallel(self, agent_classes: List[Type[BaseAgent]]):
        """并行执行多个 Agent"""
        agents = [cls(self.ctx) for cls in agent_classes]
        names = [a.name for a in agents]

        print(f"\n🤖 [{self._current_index + 1}/{len(self._pipeline)}] 并行执行: {', '.join(names)}")
        print(f"   {'-'*50}")

        group = ParallelAgentGroup(agents)
        results = await group.execute_all()

        # 检查是否有失败
        for name, result in results.items():
            if isinstance(result, Exception):
                raise result

    async def _handle_confirmation(self, agent: BaseAgent):
        """处理用户确认"""
        self.state = OrchestratorState.WAITING_FEEDBACK

        print(f"\n{'='*60}")
        print(f"⏸️  等待确认: {agent.confirmation_prompt}")
        print(f"{'='*60}")

        # 显示当前结果摘要
        result = self.ctx.get_result(agent.name)
        if result:
            self._print_result_summary(agent.name, result)

        # 获取用户输入
        feedback = await self._get_user_feedback_cli()

        if not feedback.approved:
            if feedback.regenerate_targets:
                # 回退到指定 Agent
                await self._rollback_to(feedback.regenerate_targets[0])
            else:
                raise RuntimeError(f"用户取消: {feedback.feedback_text}")

        self.state = OrchestratorState.RUNNING

    async def _get_user_feedback_cli(self) -> UserFeedback:
        """从 CLI 获取用户反馈"""
        print("\n选项:")
        print("  [Y] 确认继续")
        print("  [N] 取消")
        print("  [R] 重新生成当前阶段")
        print("  [B] 回退到指定阶段")

        while True:
            try:
                choice = input("\n请选择 [Y/N/R/B]: ").strip().upper()

                if choice == 'Y' or choice == '':
                    return UserFeedback(approved=True)
                elif choice == 'N':
                    reason = input("取消原因 (可选): ").strip()
                    return UserFeedback(approved=False, feedback_text=reason)
                elif choice == 'R':
                    # 重新生成当前阶段
                    current_agent = self._get_current_agent_name()
                    return UserFeedback(
                        approved=False,
                        regenerate_targets=[current_agent]
                    )
                elif choice == 'B':
                    # 显示可回退的阶段
                    self._print_completed_stages()
                    target = input("回退到哪个阶段? ").strip()
                    if target:
                        return UserFeedback(
                            approved=False,
                            regenerate_targets=[target]
                        )
                else:
                    print("无效选择，请重试")
            except EOFError:
                # 非交互模式，自动确认
                return UserFeedback(approved=True)

    def _get_current_agent_name(self) -> str:
        """获取当前 Agent 名称"""
        stage = self._pipeline[self._current_index]
        if isinstance(stage, list):
            return stage[0].name
        return stage.name

    def _print_completed_stages(self):
        """打印已完成的阶段"""
        print("\n已完成的阶段:")
        for name, status in self.ctx.agent_status.items():
            if status == AgentStatus.COMPLETED:
                print(f"  - {name}")

    def _print_result_summary(self, agent_name: str, result: Any):
        """打印结果摘要"""
        print(f"\n📋 {agent_name} 结果摘要:")
        if hasattr(result, '__dict__'):
            for key, value in result.__dict__.items():
                if not key.startswith('_'):
                    if isinstance(value, str) and len(value) > 100:
                        print(f"   {key}: {value[:100]}...")
                    elif isinstance(value, list):
                        print(f"   {key}: [{len(value)} 项]")
                    else:
                        print(f"   {key}: {value}")

    async def _rollback_to(self, target_agent: str):
        """回退到指定 Agent"""
        logger.info(f"回退到 Agent: {target_agent}")

        # 找到目标 Agent 的索引
        target_index = None
        for i, stage in enumerate(self._pipeline):
            if isinstance(stage, list):
                for agent_cls in stage:
                    if agent_cls.name == target_agent:
                        target_index = i
                        break
            else:
                if stage.name == target_agent:
                    target_index = i
                    break

        if target_index is None:
            raise ValueError(f"未找到 Agent: {target_agent}")

        # 清理目标及之后的状态
        for i in range(target_index, len(self._pipeline)):
            stage = self._pipeline[i]
            if isinstance(stage, list):
                for agent_cls in stage:
                    self.ctx.set_status(agent_cls.name, AgentStatus.PENDING)
            else:
                self.ctx.set_status(stage.name, AgentStatus.PENDING)

        # 重置索引
        self._current_index = target_index

        print(f"\n🔄 回退到: {target_agent}")

        # 继续执行
        await self._execute_pipeline()

    def _setup_context_events(self):
        """设置上下文事件处理器"""
        # 转发上下文事件到编排器事件
        async def forward_event(data):
            event_type = data.get("type", "unknown")
            await self._emit(f"agent_{event_type}", data)

        self.ctx.register_event_handler("agent_started", forward_event)
        self.ctx.register_event_handler("agent_completed", forward_event)
        self.ctx.register_event_handler("agent_failed", forward_event)
        self.ctx.register_event_handler("agent_progress", forward_event)

    def get_status_report(self) -> Dict[str, Any]:
        """获取状态报告"""
        return {
            "state": self.state.value,
            "current_index": self._current_index,
            "total_stages": len(self._pipeline),
            "context_summary": self.ctx.to_summary() if self.ctx else None
        }
