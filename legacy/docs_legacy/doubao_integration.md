# 火山引擎豆包视频生成集成说明

## 概述

已成功将火山引擎豆包 SeeDance 1.5 Pro 模型集成到视频生成系统中。

## 集成内容

### 1. 环境变量配置 (`.env`)

添加了火山引擎 API 密钥：

```env
ARK_API_KEY=c7eea02b-aec5-4302-a47c-b80a5a0ffb23
```

### 2. 配置文件更新 (`config/config.yaml`)

更新了视频生成配置：

```yaml
video_generation:
  provider: "doubao"  # 使用火山引擎豆包
  base_url: "https://ark.cn-beijing.volces.com/api/v3"
  api_key_env: "ARK_API_KEY"
  model: "doubao-seedance-1-5-pro-251215"
  ratio: "adaptive"  # 视频宽高比: "adaptive", "16:9", "9:16", "1:1"
  duration: 5  # 视频时长（秒），支持 5 或 10
  generate_audio: true  # 是否生成音频
  watermark: false  # 是否添加水印
```

### 3. 新增模块

#### `src/core/doubao_video_generator.py`

火山引擎豆包视频生成器类，实现了：
- 图像预处理和 base64 编码
- 视频生成任务创建
- 任务状态轮询
- 视频下载

#### 更新 `src/core/video_generator_api.py`

- 添加了对火山引擎豆包的支持
- 根据 `provider` 配置自动选择生成器
- 保持了对原有 MiniMax 和 Veo 的兼容性

### 4. 依赖更新 (`requirements.txt`)

添加了火山引擎 SDK：

```
volcengine-python-sdk[ark]>=1.0.0
```

## 使用方法

### 安装依赖

```bash
pip install 'volcengine-python-sdk[ark]'
```

或安装所有依赖：

```bash
pip install -r requirements.txt
```

### 配置切换

在 `config/config.yaml` 中修改 `provider` 字段即可切换视频生成模型：

- `provider: "doubao"` - 使用火山引擎豆包
- `provider: "veo"` - 使用 Google Veo 3.1 Pro
- `provider: "minimax"` - 使用 MiniMax Hailuo 2.3

### 测试

运行测试脚本：

```bash
python test_code/test_doubao_video.py
```

**注意**: 需要先准备测试图片，或修改脚本中的 `test_image` 路径。

## 参数说明

### 火山引擎豆包特有参数

| 参数 | 类型 | 说明 | 可选值 |
|------|------|------|--------|
| `ratio` | string | 视频宽高比 | "adaptive", "16:9", "9:16", "1:1" |
| `duration` | int | 视频时长（秒） | 5 或 10 |
| `generate_audio` | bool | 是否生成音频 | true/false |
| `watermark` | bool | 是否添加水印 | true/false |

### API 调用示例

```python
from src.core.video_generator_api import VideoGeneratorAPI

# 初始化生成器（自动读取配置）
generator = VideoGeneratorAPI()

# 生成视频
video_path = generator.generate_from_image(
    image_path="path/to/image.jpg",
    prompt="女孩抱着狐狸，温柔地看向镜头",
    output_path="outputs/videos/output.mp4",
    duration=5  # 5秒视频
)
```

## 与原有系统的兼容性

- **完全兼容**: 所有原有的视频生成流程无需修改
- **自动切换**: 根据配置文件自动选择生成器
- **统一接口**: `generate_from_image()` 方法保持一致

## 注意事项

1. **API 密钥**: 确保 `.env` 文件中配置了正确的 `ARK_API_KEY`
2. **网络访问**: 需要能够访问火山引擎 API 服务器（`ark.cn-beijing.volces.com`）
3. **视频时长**: 豆包模型仅支持 5 秒或 10 秒视频
4. **图像格式**: 支持常见图像格式（JPEG, PNG 等）

## 成本对比

| 模型 | 时长 | 音频 | 预估成本 |
|------|------|------|----------|
| 豆包 SeeDance 1.5 Pro | 5秒 | 支持 | 待确认 |
| Google Veo 3.1 Pro | 8秒 | 不支持 | 较高 |
| MiniMax Hailuo 2.3 | 6秒 | 不支持 | 中等 |

## 故障排查

### 常见问题

1. **API 密钥错误**
   - 检查 `.env` 文件中的 `ARK_API_KEY` 是否正确
   - 确认密钥有效且有足够配额

2. **导入错误**
   - 运行 `pip install 'volcengine-python-sdk[ark]'`
   - 确认 SDK 版本 >= 1.0.0

3. **视频生成超时**
   - 检查网络连接
   - 增加 `config.yaml` 中的 `polling.max_wait` 值

4. **图像格式问题**
   - 确保图像是有效的 JPEG 或 PNG 格式
   - 检查图像文件大小（建议 < 5MB）

## 后续优化建议

1. **首尾帧约束**: 实现类似 Veo 的首尾帧约束功能
2. **批量生成**: 支持批量视频生成
3. **进度回调**: 添加生成进度回调机制
4. **错误重试**: 增强错误处理和自动重试逻辑
