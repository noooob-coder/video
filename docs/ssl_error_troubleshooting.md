# SSL连接错误诊断和解决方案

## 错误信息
```
[SSL: UNEXPECTED_EOF_WHILE_READING] EOF occurred in violation of protocol (_ssl.c:1016)
```

## 问题原因

这是一个SSL/TLS连接错误，通常由以下原因引起：

1. **网络不稳定** - 连接在SSL握手过程中中断
2. **API服务器问题** - 服务器端突然关闭连接
3. **防火墙/代理干扰** - 中间设备干扰SSL连接
4. **SSL版本不兼容** - 客户端和服务器SSL版本不匹配
5. **超时** - 连接建立时间过长

## 解决方案

### 方案1: 重试（最简单）

SSL错误通常是临时性的，重新运行即可：

```bash
python main.py --theme "你的主题"
```

### 方案2: 检查网络连接

```bash
# 测试API连接
python test_api_connection.py

# 检查网络
ping ai.t8star.cn
```

### 方案3: 增加超时和重试配置

编辑 `config/config.yaml`:

```yaml
image_generation:
  timeout: 900  # 增加到15分钟

  # 添加重试配置
  retry:
    max_retries: 5  # 增加重试次数
    retry_delay: 15  # 增加重试延迟
    backoff_multiplier: 2.0  # 增加退避倍数
```

### 方案4: 修改SSL配置（高级）

如果问题持续，可以尝试修改SSL验证设置。

编辑 `src/core/image_generator.py`，找到HTTP请求部分，添加：

```python
import ssl
import httpx

# 创建自定义SSL上下文
ssl_context = ssl.create_default_context()
ssl_context.check_hostname = False
ssl_context.verify_mode = ssl.CERT_NONE

# 使用自定义SSL上下文
client = httpx.Client(
    timeout=timeout,
    verify=False  # 禁用SSL验证（仅用于调试）
)
```

**注意**: 禁用SSL验证会降低安全性，仅用于调试。

### 方案5: 使用代理

如果网络环境有限制，可以配置代理：

```bash
# Windows
set HTTP_PROXY=http://your-proxy:port
set HTTPS_PROXY=http://your-proxy:port

# Linux/Mac
export HTTP_PROXY=http://your-proxy:port
export HTTPS_PROXY=http://your-proxy:port
```

### 方案6: 切换网络

- 尝试切换到不同的网络（WiFi/有线/移动热点）
- 检查是否有VPN干扰

## 推荐步骤

1. **首先**: 直接重试，SSL错误通常是临时的
2. **如果持续**: 运行 `python test_api_connection.py` 诊断
3. **如果API可达**: 增加超时和重试配置
4. **如果仍失败**: 检查网络环境和防火墙设置

## 当前状态

根据错误日志，系统已经：
- ✅ 成功生成了镜头1-5的起始帧和结束帧
- ✅ 成功生成了镜头6的起始帧
- ❌ 在生成镜头6的结束帧时遇到SSL错误

**好消息**: 大部分工作已完成，只需要重新生成镜头6-9的结束帧。

## 快速恢复

由于已经生成了部分内容，您可以：

1. **直接重试**: 系统会跳过已生成的帧
2. **单独生成失败的镜头**: 修改代码只生成镜头6-9

## 预防措施

为了避免将来出现此问题：

1. **使用稳定的网络连接**
2. **增加超时配置**
3. **启用自动重试**
4. **监控网络状态**

## 技术细节

SSL错误发生在：
- 文件: `src/core/image_generator.py`
- 操作: 多图生图（multi-image generation）
- 阶段: SSL握手或数据传输

这表明网络连接在传输大量数据（多个参考图片）时中断。

## 建议

**立即操作**: 直接重新运行，SSL错误通常不会重复出现。

```bash
python main.py --theme "你的主题"
```

系统会自动跳过已生成的帧，从失败的地方继续。
