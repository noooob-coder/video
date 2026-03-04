# 简化视频工作流（当前唯一主线）

本仓库已整理为 **Simple Workflow 优先**。  
旧版 Multi-Agent / 主工作流代码已归档到 `legacy/`，不再作为当前主线维护。

## 当前入口

- 主入口：`python main.py "你的主题"`
- 等价入口：`python simple_workflow_main.py "你的主题"`

`main.py` 现在会直接转发到 `simple_workflow_main.py`。

## 快速开始

```bash
conda create -n video_generate python=3.10
conda activate video_generate
pip install -r requirements.txt
Copy-Item .env.example .env
```

最小运行：

```bash
python main.py "一个钢琴家去剧院表演并且获得观众的掌声"
```

常用参数：

```bash
python simple_workflow_main.py "一个钢琴家去剧院表演并且获得观众的掌声" --script-source isolated --upscale-mode local
python simple_workflow_main.py "主题" --no-video
python simple_workflow_main.py "主题" --video-duration 8
python simple_workflow_main.py "主题" --no-continuity-tags
```

## 当前目录说明

- `simple_workflow_main.py`: 简化工作流 CLI
- `src/simple_video_workflow/`: 简化工作流主实现
- `src/core/`: 底层 API 客户端与配置管理（简化工作流依赖）
- `src/utils/`: 通用工具（包含视频合并）
- `config/`: 运行配置（包含 image/video/llm 配置）
- `docs/simplified_workflow.md`: 简化工作流说明
- `docs/shot_transition_naturalness.md`: 分镜衔接建议
- `docs/ssl_error_troubleshooting.md`: SSL/连接问题排障
- `legacy/`: 归档的旧工作流代码与文档（不再主线维护）

## 说明

- 当前默认风格基线：写实电影实拍。
- `isolated` 模式下，已启用更稳健的 `FRAME/VIDEO` 解析与本地门禁，降低格式漂移导致的污染风险。
- 若遇到证书问题，可参考 `docs/ssl_error_troubleshooting.md`。
