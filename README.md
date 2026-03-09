# 简化视频工作流（当前唯一主线）

本仓库已整理为 **Simple Workflow 优先**。  
旧版 Multi-Agent / 主工作流代码已归档到 `legacy/`，不再作为当前主线维护。

## 当前入口

- 主入口：`python main.py "你的主题"`
- 等价入口：`python simple_workflow_main.py "你的主题"`
- 高级剧本桥接入口：`python advanced_script_main.py "你的主题" --advanced-script-engine-root "<step12_script_engine>"`
- 一键串行入口：`python dual_workflow_main.py "你的主题" --advanced-script-engine-root "<step12_script_engine>"`
- 单镜头返工入口：`python revise_shot_main.py --run-dir "<输出目录>" --shot 4 --edit "修改要求"`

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
python simple_workflow_main.py "主题" --script-source advanced --advanced-script-engine-root "C:\path\step12_script_engine"
python simple_workflow_main.py --script-source external_bundle --script-bundle "outputs\advanced_script\20260309_120000\external_script\bridge_bundle.json"
python advanced_script_main.py "主题" --advanced-script-engine-root "C:\path\step12_script_engine"
python dual_workflow_main.py "主题" --advanced-script-engine-root "C:\path\step12_script_engine"
python simple_workflow_main.py "主题" --no-video
python simple_workflow_main.py "主题" --video-duration 8
python simple_workflow_main.py "主题" --video-audio on
python simple_workflow_main.py "主题" --video-audio off
python simple_workflow_main.py "主题" --no-continuity-tags
python main.py "主题" --character-reference-image "C:\path\hero.jpg"
python main.py "主题" --style-board-image "C:\path\moodboard.jpg"
python main.py "主题" --character-reference-image "C:\path\hero.jpg" --style-board-image "C:\path\moodboard.jpg"
python revise_shot_main.py --run-dir "outputs\simple_workflow\20260309_103711" --shot 4 --edit "他应该面向观众席，而且观众席要有人" --frame-only
```

参考图说明：

- `--character-reference-image`：可选角色参考图，作用于 `character_reference` 步骤，用于锁定人物身份形象。
- `--style-board-image`：可选风格板/情绪板图片，先提取为风格文字，再注入分镜/图格生图提示词。
- 风格板提取结果**只用于分镜生图**，**不参与角色参考图生成**。
- `--script-source advanced`：调用外部 Step10/12/13/14 高级剧本引擎，桥接为当前 simple workflow 可消费的 9 镜头文本轨，并生成对白/旁白/静默音频计划。
- `--script-source external_bundle`：直接消费已有 `bridge_bundle.json`，适合复跑生图/视频而不重跑高级剧本。
- `--advanced-script-engine-root`：外部高级剧本仓库根目录。
- `--step12-trace`：已有高级 trace 时可直接桥接，支持 Step12 / Step13 / Step14 输入。
- `--script-bundle`：已有 `bridge_bundle.json` 路径。
- `--advanced-script-fallback {isolated,simple,none}`：高级剧本桥接失败时的回退策略。
- `--video-audio {auto,on,off}`：视频音频策略；`auto` 沿用 `config/config.yaml`，`on/off` 只覆盖本次运行。

高级剧本桥接输出：

- `external_script/bridge_bundle.json`：标准桥接协议文件，下游只消费这个文件。
- `external_script/step14_trace.json`：复制到当前 run 目录的高级 trace。
- `external_script/bridge_report.md`：场景选择、压缩/展开、shot 映射与音频分配报告。
- `audio_plan.json`：每个镜头的 `dialogue / voiceover / ambient_only / silent` 计划。
- `subtitle_script.txt`：对白/旁白的可读脚本导出。
- `video_generation_prompts.txt`：真正喂给视频模型的提示词；当 `video_generation.generate_audio=true` 时会自动把音频计划注入进去。
- 如果你用 `--video-audio on`，即使配置文件里当前是关闭状态，也会在本次运行里强制打开音频生成。
- 如果你用 `--video-audio off`，则本次运行强制关闭，便于只测画面不测声音。

高级剧本仓库路径可以配置到 `config/config.yaml`：

```yaml
simple_workflow:
  advanced_script:
    engine_root: "C:\\Users\\Administrator\\video_generate\\test_code\\step12_script_engine"
```

配置后可直接运行：

```bash
python dual_workflow_main.py "主题"
python simple_workflow_main.py "主题" --script-source advanced
```

外部高级剧本引擎现在使用独立密钥，不再复用主工作流的 `OPENAI_API_KEY`。请在
`test_code/step12_script_engine/.env` 中配置：

```bash
STEP12_OPENAI_API_KEY=你的_step12_openai_key
```

可直接从 `test_code/step12_script_engine/.env.example` 复制一份为 `.env` 再填写。

## 当前目录说明

- `simple_workflow_main.py`: 简化工作流 CLI
- `advanced_script_main.py`: 外部 Step10/12/13/14 -> `bridge_bundle.json` CLI
- `dual_workflow_main.py`: 外部高级剧本 + simple workflow 一键入口
- `revise_shot_main.py`: 根目录单镜头返工 CLI
- `src/simple_video_workflow/`: 简化工作流主实现
- `src/core/`: 底层 API 客户端与配置管理（简化工作流依赖）
- `src/utils/`: 通用工具（包含视频合并）
- `config/`: 运行配置（包含 image/video/llm 配置）
- `docs/simplified_workflow.md`: 简化工作流说明
- `docs/shot_transition_naturalness.md`: 分镜衔接建议
- `docs/ssl_error_troubleshooting.md`: SSL/连接问题排障
- `legacy/`: 归档的旧工作流代码（不再主线维护）

## 说明

- 当前默认风格基线：写实电影实拍。
- `isolated` 模式下，已启用更稳健的 `FRAME/VIDEO` 解析与本地门禁，降低格式漂移导致的污染风险。
- 若遇到证书问题，可参考 `docs/ssl_error_troubleshooting.md`。
