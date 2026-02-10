"""
Agent 基类 (v1.0)
所有 Agent 继承此基类，实现统一的接口和通信机制
"""
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Type
import logging
import asyncio
from datetime import datetime

from .context import AgentContext, AgentStatus, AgentMessage, UserFeedback


class BaseAgent(ABC):
    """
    Agent 基类

    所有 Agent 必须继承此类并实现 run() 方法
    """

    # Agent 名称，子类必须覆盖
    name: str = "BaseAgent"

    # Agent 描述
    description: str = "Base agent class"

    # 是否需要用户确认才能继续
    requires_confirmation: bool = False

    # 依赖的 Agent 列表（必须在这些 Agent 完成后才能运行）
    dependencies: List[str] = []

    # 确认点描述（用于告诉用户在确认什么）
    confirmation_prompt: str = "是否继续？"

    # 最大重试次数（默认 3 次）
    max_retries: int = 3

    # 重试延迟（秒，默认 2 秒）
    retry_delay: float = 2.0

    def __init__(self, ctx: AgentContext):
        self.ctx = ctx
        self.logger = logging.getLogger(f"agent.{self.name}")
        self._start_time: Optional[datetime] = None
        self._end_time: Optional[datetime] = None
        self._retry_count: int = 0

    @abstractmethod
    async def run(self) -> Any:
        """
        执行 Agent 任务

        子类必须实现此方法
        Returns:
            Any: Agent 执行结果
        """
        pass

    async def execute(self) -> Any:
        """
        执行 Agent（带状态管理、错误处理和重试机制）

        这是外部调用的入口，会自动处理状态更新、错误和重试
        """
        self._start_time = datetime.now()
        self.ctx.set_status(self.name, AgentStatus.RUNNING)
        self._retry_count = 0

        last_error = None

        # 重试循环
        for attempt in range(self.max_retries):
            try:
                # 检查依赖
                await self._check_dependencies()

                # 发送开始事件
                if attempt == 0:
                    await self.ctx.emit_event("agent_started", {
                        "agent": self.name,
                        "timestamp": self._start_time.isoformat()
                    })
                else:
                    await self.ctx.emit_event("agent_retry", {
                        "agent": self.name,
                        "attempt": attempt + 1,
                        "max_retries": self.max_retries,
                        "timestamp": datetime.now().isoformat()
                    })

                # 执行任务
                if attempt == 0:
                    self.log_info(f"开始执行")
                else:
                    self.log_warning(f"重试执行 (第 {attempt + 1}/{self.max_retries} 次)")

                result = await self.run()

                # 保存结果
                self.ctx.set_result(self.name, result)

                # 如果需要确认，等待用户反馈
                if self.requires_confirmation and not self.ctx.auto_approve:
                    await self._wait_for_confirmation()

                # 更新状态
                self._end_time = datetime.now()
                self.ctx.set_status(self.name, AgentStatus.COMPLETED)

                # 发送完成事件
                await self.ctx.emit_event("agent_completed", {
                    "agent": self.name,
                    "duration": (self._end_time - self._start_time).total_seconds(),
                    "timestamp": self._end_time.isoformat(),
                    "retry_count": self._retry_count
                })

                if self._retry_count > 0:
                    self.log_info(f"执行成功（经过 {self._retry_count} 次重试）")
                else:
                    self.log_info(f"执行完成")

                return result

            except Exception as e:
                last_error = e
                self._retry_count = attempt + 1

                # 检查是否应该重试
                if attempt < self.max_retries - 1 and self.should_retry(e, attempt):
                    self.log_warning(f"执行失败: {e}，将在 {self.retry_delay} 秒后重试...")
                    await asyncio.sleep(self.retry_delay)
                    continue
                else:
                    # 所有重试都失败了或不应该重试
                    self._end_time = datetime.now()
                    self.ctx.set_status(self.name, AgentStatus.FAILED)
                    self.ctx.set_error(self.name, str(e))

                    # 发送失败事件
                    await self.ctx.emit_event("agent_failed", {
                        "agent": self.name,
                        "error": str(e),
                        "timestamp": self._end_time.isoformat(),
                        "retry_count": self._retry_count
                    })

                    if self._retry_count > 1:
                        self.log_error(f"执行失败（已重试 {self._retry_count} 次）: {e}")
                    else:
                        self.log_error(f"执行失败: {e}")
                    raise

    async def _check_dependencies(self):
        """检查依赖的 Agent 是否已完成"""
        for dep in self.dependencies:
            status = self.ctx.get_status(dep)
            if status != AgentStatus.COMPLETED:
                raise RuntimeError(
                    f"依赖的 Agent '{dep}' 未完成 (状态: {status.value})"
                )

    async def _wait_for_confirmation(self):
        """等待用户确认"""
        self.ctx.set_status(self.name, AgentStatus.WAITING_CONFIRMATION)

        await self.ctx.emit_event("agent_waiting_confirmation", {
            "agent": self.name,
            "prompt": self.confirmation_prompt
        })

        self.log_info(f"等待用户确认: {self.confirmation_prompt}")

        # 等待用户反馈
        feedback = await self.ctx.request_user_feedback()

        if not feedback.approved:
            raise RuntimeError(f"用户拒绝: {feedback.feedback_text}")

    def should_retry(self, error: Exception, attempt: int) -> bool:
        """
        判断是否应该重试（子类可以覆盖此方法自定义重试逻辑）

        Args:
            error: 发生的异常
            attempt: 当前尝试次数（从 0 开始）

        Returns:
            bool: 是否应该重试
        """
        # 默认行为：所有异常都重试，直到达到最大重试次数
        return True

    # ==================== 通信方法 ====================

    async def send_to(self, target_agent: str, message_type: str, data: Dict[str, Any]):
        """发送消息给其他 Agent"""
        message = AgentMessage(
            from_agent=self.name,
            to_agent=target_agent,
            message_type=message_type,
            data=data
        )
        await self.ctx.send_message(message)
        self.log_debug(f"发送消息到 {target_agent}: {message_type}")

    async def receive_from(self, from_agent: str, timeout: float = None) -> Optional[Dict[str, Any]]:
        """接收来自特定 Agent 的消息"""
        message = await self.ctx.receive_message(self.name, timeout)
        if message and message.from_agent == from_agent:
            self.log_debug(f"收到来自 {from_agent} 的消息: {message.message_type}")
            return message.data
        return None

    async def broadcast(self, message_type: str, data: Dict[str, Any]):
        """广播消息给所有 Agent"""
        message = AgentMessage(
            from_agent=self.name,
            to_agent="*",  # 广播
            message_type=message_type,
            data=data
        )
        await self.ctx.send_message(message)
        self.log_debug(f"广播消息: {message_type}")

    # ==================== 日志方法 ====================

    def log_info(self, message: str):
        """记录信息日志"""
        self.logger.info(f"[{self.name}] {message}")

    def log_warning(self, message: str):
        """记录警告日志"""
        self.logger.warning(f"[{self.name}] {message}")

    def log_error(self, message: str):
        """记录错误日志"""
        self.logger.error(f"[{self.name}] {message}")

    def log_debug(self, message: str):
        """记录调试日志"""
        self.logger.debug(f"[{self.name}] {message}")

    # ==================== 进度报告 ====================

    async def report_progress(self, current: int, total: int, message: str = ""):
        """报告进度"""
        progress = current / total if total > 0 else 0
        await self.ctx.emit_event("agent_progress", {
            "agent": self.name,
            "current": current,
            "total": total,
            "progress": progress,
            "message": message
        })

    # ==================== 工具方法 ====================

    def get_shared_data(self, key: str) -> Any:
        """获取共享数据"""
        return getattr(self.ctx, key, None)

    def set_shared_data(self, key: str, value: Any):
        """设置共享数据"""
        if hasattr(self.ctx, key):
            setattr(self.ctx, key, value)
        else:
            raise AttributeError(f"AgentContext 没有属性: {key}")


class ParallelAgentGroup:
    """
    并行 Agent 组

    用于同时执行多个独立的 Agent
    """

    def __init__(self, agents: List[BaseAgent]):
        self.agents = agents

    async def execute_all(self) -> Dict[str, Any]:
        """并行执行所有 Agent"""
        tasks = [agent.execute() for agent in self.agents]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        return {
            agent.name: result
            for agent, result in zip(self.agents, results)
        }
