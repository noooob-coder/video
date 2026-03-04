# Agent 重试机制文档

## 概述

从 v7.3.3 开始，所有 Agent 都支持自动重试机制。当 Agent 执行失败时，系统会自动重试，而不是直接失败。

## 默认行为

### 重试参数

每个 Agent 都有以下默认重试参数：

```python
class BaseAgent(ABC):
    # 最大重试次数（默认 3 次）
    max_retries: int = 3

    # 重试延迟（秒，默认 2 秒）
    retry_delay: float = 2.0
```

### 重试流程

1. **首次执行**：Agent 正常执行 `run()` 方法
2. **失败检测**：如果抛出异常，捕获并记录
3. **重试判断**：
   - 检查是否还有重试机会（`attempt < max_retries - 1`）
   - 调用 `should_retry(error, attempt)` 判断是否应该重试
4. **延迟重试**：等待 `retry_delay` 秒后重试
5. **最终失败**：所有重试都失败后，抛出最后一次的异常

### 日志输出

```
[INFO] 开始执行
[WARNING] 执行失败: ConnectionError，将在 2.0 秒后重试...
[WARNING] 重试执行 (第 2/3 次)
[WARNING] 执行失败: ConnectionError，将在 2.0 秒后重试...
[WARNING] 重试执行 (第 3/3 次)
[INFO] 执行成功（经过 2 次重试）
```

## 自定义重试行为

### 方法 1：修改重试参数

在子类中覆盖默认参数：

```python
class MyCustomAgent(BaseAgent):
    name = "MyCustomAgent"
    description = "自定义 Agent"

    # 增加重试次数
    max_retries = 5

    # 增加重试延迟
    retry_delay = 5.0

    async def run(self) -> Any:
        # Agent 逻辑
        pass
```

### 方法 2：自定义重试逻辑

覆盖 `should_retry()` 方法来实现自定义重试逻辑：

```python
class SmartRetryAgent(BaseAgent):
    name = "SmartRetryAgent"
    description = "智能重试 Agent"

    def should_retry(self, error: Exception, attempt: int) -> bool:
        """
        自定义重试逻辑

        Args:
            error: 发生的异常
            attempt: 当前尝试次数（从 0 开始）

        Returns:
            bool: 是否应该重试
        """
        # 示例 1：只重试特定类型的错误
        if isinstance(error, (ConnectionError, TimeoutError)):
            return True

        # 示例 2：对于其他错误不重试
        return False

    async def run(self) -> Any:
        # Agent 逻辑
        pass
```

### 方法 3：动态调整重试延迟

使用指数退避策略：

```python
class ExponentialBackoffAgent(BaseAgent):
    name = "ExponentialBackoffAgent"
    description = "指数退避重试 Agent"

    max_retries = 5
    retry_delay = 1.0  # 初始延迟

    async def execute(self) -> Any:
        """覆盖 execute 方法以实现指数退避"""
        original_delay = self.retry_delay

        for attempt in range(self.max_retries):
            try:
                # 调整延迟（指数增长）
                self.retry_delay = original_delay * (2 ** attempt)

                # 调用父类的执行逻辑
                return await super().execute()
            except Exception as e:
                if attempt == self.max_retries - 1:
                    raise
                continue

        # 恢复原始延迟
        self.retry_delay = original_delay

    async def run(self) -> Any:
        # Agent 逻辑
        pass
```

## 实际应用示例

### 示例 1：CompleteFrameAgent 重试

图像生成可能因为 API 限流失败，应该重试：

```python
class CompleteFrameAgent(BaseAgent):
    name = "CompleteFrameAgent"
    description = "生成完整帧"

    # 图像生成可能需要更多重试
    max_retries = 5
    retry_delay = 3.0

    def should_retry(self, error: Exception, attempt: int) -> bool:
        """只重试 API 相关错误"""
        error_str = str(error).lower()

        # 重试的错误类型
        retryable_errors = [
            'rate limit',
            'timeout',
            'connection',
            'service unavailable',
            '429',  # Too Many Requests
            '503',  # Service Unavailable
        ]

        return any(err in error_str for err in retryable_errors)

    async def run(self) -> Any:
        # 生成完整帧的逻辑
        pass
```

### 示例 2：VideoGeneratorAgent 重试

视频生成失败应该重试，但某些错误不应该重试：

```python
class VideoGeneratorAgent(BaseAgent):
    name = "VideoGeneratorAgent"
    description = "生成视频"

    max_retries = 3
    retry_delay = 10.0  # 视频生成需要更长延迟

    def should_retry(self, error: Exception, attempt: int) -> bool:
        """智能判断是否应该重试"""
        error_str = str(error).lower()

        # 不应该重试的错误（内容违规、参数错误等）
        non_retryable_errors = [
            'content policy',
            'invalid parameter',
            'invalid prompt',
            'unsupported format',
        ]

        if any(err in error_str for err in non_retryable_errors):
            return False

        # 其他错误都重试
        return True

    async def run(self) -> Any:
        # 生成视频的逻辑
        pass
```

### 示例 3：BeatBreakdownAgent 重试

剧本拆解失败可能是因为 LLM 输出格式错误，应该重试：

```python
class BeatBreakdownAgent(BaseAgent):
    name = "BeatBreakdownAgent"
    description = "拆解剧本为镜头"

    max_retries = 3
    retry_delay = 2.0

    def should_retry(self, error: Exception, attempt: int) -> bool:
        """判断是否应该重试"""
        error_str = str(error).lower()

        # 解析错误应该重试
        retryable_errors = [
            'parse',
            'format',
            'invalid',
            'markdown',
            'table',
        ]

        return any(err in error_str for err in retryable_errors)

    async def run(self) -> Any:
        # 拆解剧本的逻辑
        pass
```

## 事件通知

重试过程中会触发以下事件：

### agent_retry 事件

```python
{
    "agent": "CompleteFrameAgent",
    "attempt": 2,
    "max_retries": 3,
    "timestamp": "2026-02-07T10:30:45.123456"
}
```

### agent_completed 事件（包含重试次数）

```python
{
    "agent": "CompleteFrameAgent",
    "duration": 15.5,
    "timestamp": "2026-02-07T10:30:50.123456",
    "retry_count": 2  # 经过 2 次重试后成功
}
```

### agent_failed 事件（包含重试次数）

```python
{
    "agent": "CompleteFrameAgent",
    "error": "ConnectionError: Failed to connect",
    "timestamp": "2026-02-07T10:30:55.123456",
    "retry_count": 3  # 重试 3 次后仍然失败
}
```

## 配置建议

### 不同类型 Agent 的推荐配置

| Agent 类型 | max_retries | retry_delay | 原因 |
|-----------|-------------|-------------|------|
| 文本生成（Script、Beat） | 3 | 2.0s | LLM 输出格式可能不稳定 |
| 图像生成（Scene、Frame） | 5 | 3.0s | API 限流较常见 |
| 视频生成（Video） | 3 | 10.0s | 生成时间长，需要更长延迟 |
| 本地处理（Analysis） | 2 | 1.0s | 本地处理较稳定 |

## 最佳实践

1. **合理设置重试次数**：
   - 不要设置过多重试（浪费时间和成本）
   - 不要设置过少重试（降低成功率）
   - 推荐 3-5 次

2. **合理设置重试延迟**：
   - API 限流：3-5 秒
   - 网络超时：2-3 秒
   - 服务不可用：5-10 秒

3. **智能判断是否重试**：
   - 临时错误（网络、限流）：应该重试
   - 永久错误（参数错误、内容违规）：不应该重试

4. **记录重试信息**：
   - 使用日志记录每次重试
   - 在事件中包含重试次数
   - 帮助调试和优化

5. **用户体验**：
   - 显示重试进度给用户
   - 说明为什么重试
   - 避免让用户等待太久

## 监控和调试

### 查看重试统计

```python
# 在 AgentContext 中添加重试统计
total_retries = sum(
    agent_status.get('retry_count', 0)
    for agent_status in ctx.agent_statuses.values()
)

print(f"总重试次数: {total_retries}")
```

### 调试重试问题

```python
# 启用详细日志
import logging
logging.getLogger('agent').setLevel(logging.DEBUG)

# 查看每次重试的详细信息
```

## 总结

重试机制显著提高了系统的鲁棒性：

- ✅ **自动恢复**：临时错误自动恢复，无需人工干预
- ✅ **提高成功率**：减少因临时问题导致的失败
- ✅ **灵活配置**：每个 Agent 可以自定义重试策略
- ✅ **智能判断**：可以根据错误类型决定是否重试
- ✅ **用户友好**：清晰的日志和进度提示

---

**版本**: v7.3.3
**更新日期**: 2026-02-07
