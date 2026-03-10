# 简化工作流说明

## 1. 概览

当前主线是 `Simple Workflow`：

- 输入主题，生成角色参考图、九宫格分镜、裁剪帧，以及可选视频。
- 主入口是 `main.py`，它会转发到 `simple_workflow_main.py`。
- 单镜头修改走独立返工入口 `revise_shot_main.py`，不和主工作流混用。

默认风格基线：

- 写实电影实拍
- 非动漫、非卡通、非插画
- ultra realistic 质感增强默认常驻

## 2. CLI 入口

### 主工作流

```bash
python main.py "一个钢琴家去剧院表演并且获得观众的掌声"
python simple_workflow_main.py "一个钢琴家去剧院表演并且获得观众的掌声"
```

### 单镜头返工

```bash
python revise_shot_main.py --run-dir "outputs\simple_workflow\20260309_103711" --shot 4 --edit "他应该面向观众席，而且观众席要有人"
```

## 3. 主工作流参数

核心参数：

- `theme`：主题，必填
- `prompt_enhancement`：可选追加增强词
- `--script-source {isolated,simple,main}`：分镜来源，默认 `isolated`
- `--special-requests` / `-r`：额外要求
- `--upscale-mode {local,api,skip}`：高清化模式
- `--with-video` / `--no-video`：是否生成视频
- `--video-duration`：固定单镜头时长，范围 `4-12`
- `--total-duration`：总时长预算
- `--optimize-video-prompts` / `--no-optimize-video-prompts`：是否基于首帧优化视频提示词
- `--continuity-tags` / `--no-continuity-tags`：是否启用连续性标签

## 4. 可选参考图输入

### 角色参考图

```bash
python main.py "主题" --character-reference-image "C:\path\hero.jpg"
```

说明：

- `--character-reference-image` 是可选参数
- 输入的是角色参考图文件路径
- 作用在 `character_reference` 步骤，用于锁定人物身份、脸型、发型、体型、服装线索
- 不传时，角色参考图按原逻辑自动生成

### 风格板 / 情绪板

```bash
python main.py "主题" --style-board-image "C:\path\moodboard.jpg"
```

说明：

- `--style-board-image` 是可选参数
- 输入的是风格板或情绪板图片路径
- 系统会先用视觉模型提取风格文字，再把这段文字加入分镜生图提示词
- 风格板图片本身不会直接作为分镜生图的图片输入

### 两者同时传入

```bash
python main.py "主题" --character-reference-image "C:\path\hero.jpg" --style-board-image "C:\path\moodboard.jpg"
```

作用域说明：

- 角色参考图：只影响角色参考图生成，以及后续分镜中的人物身份一致性
- 风格板提取结果：只影响分镜/图格生图
- 风格板提取结果**不参与角色参考图生成**

这是为了避免风格板中的构图、空间层次、景别倾向把 `character_reference` 带偏。

## 5. 工作流步骤

主工作流按下面顺序执行：

1. 生成主角参考图（单图多姿态）
2. 生成 `frame_descriptions` 和 `video_prompts`
3. 生成 3x3 九宫格分镜图
4. 裁剪九宫格，得到 9 张分镜首帧
5. 对帧图做高清化，或按配置跳过
6. 可选：基于首帧优化视频提示词
7. 可选：逐镜头生成视频并合并

## 6. 输出目录

每次运行会生成一个新的时间戳目录：

```text
outputs/simple_workflow/<timestamp>/
```

常见输出文件：

- `character_reference.png`：主角参考图
- `character_reference_input.*`：用户传入的角色参考图副本
- `style_board_input.*`：用户传入的风格板副本
- `style_board_prompt.txt`：从风格板提取出的风格文字
- `frame_descriptions.txt`：九宫格分镜描述
- `video_prompts_initial.txt`：初始视频提示词
- `video_prompts.txt`：优化后视频提示词
- `video_generation_prompts.txt`：实际送入视频模型的最终提示词
- `audio_plan.json`：高级剧本桥接生成的镜头音频计划
- `subtitle_script.txt`：对白 / 旁白 / 环境声脚本导出
- `grid.png`：九宫格分镜图
- `grid_labeled.png`：带编号预览图
- `cropped/*.png`：裁剪后的 9 张图
- `frames/*.png`：高清化后的帧图
- `videos/individual/*.mp4`：分镜视频片段
- `videos/final_video.mp4`：合并成片

## 7. 单镜头返工工作流

入口：

```bash
python revise_shot_main.py --run-dir "outputs\simple_workflow\20260309_103711" --shot 4 --edit "他应该面向观众席，而且观众席要有人"
```

常见模式：

```bash
python revise_shot_main.py --run-dir "outputs\simple_workflow\20260309_103711" --shot 4 --edit "他应该面向观众席，而且观众席要有人" --frame-only
python revise_shot_main.py --run-dir "outputs\simple_workflow\20260309_103711" --shot 4 --video-only
python revise_shot_main.py --run-dir "outputs\simple_workflow\20260309_103711" --shot 4 --edit "他应该面向观众席，而且观众席要有人"
```

行为说明：

- 这是独立于主工作流的返工链路
- 用于修改已有运行目录中的某一个镜头
- 当前默认更偏向“基于当前镜头图 + 用户文本要求”来重生
- 不需要重新调用整套剧本工作流

## 8. 常用命令示例

默认生成：

```bash
python main.py "一个钢琴家去剧院表演并且获得观众的掌声"
```

只出图，不出视频：

```bash
python main.py "一个钢琴家去剧院表演并且获得观众的掌声" --no-video
```

固定每镜头 8 秒：

```bash
python main.py "一个钢琴家去剧院表演并且获得观众的掌声" --video-duration 8
```

传角色参考图：

```bash
python main.py "一个钢琴家去剧院表演并且获得观众的掌声" --character-reference-image "C:\path\hero.jpg"
```

传风格板：

```bash
python main.py "一个钢琴家去剧院表演并且获得观众的掌声" --style-board-image "C:\path\moodboard.jpg"
```

同时传入两种参考图：

```bash
python main.py "一个钢琴家去剧院表演并且获得观众的掌声" --character-reference-image "C:\path\hero.jpg" --style-board-image "C:\path\moodboard.jpg"
```

## 9. 注意事项

- 如果角色参考图和主题严重不匹配，`character_reference` 的校验可能失败
- 如果风格板里包含强构图、强空间分层信号，容易影响分镜构图，但现在不会再影响角色参考图
- Windows 控制台若不是 UTF-8，底层打印特殊字符时可能出现编码问题；这和工作流逻辑本身无关
- `moviepy` 未安装时，视频合并能力不可用，但纯图片链路不受影响

## 10. 高级剧本桥接

当你需要更强的剧情结构、可回溯的 `scene_id`、以及后续更稳定的单镜头返工时，可以使用外部 Step10 / Step12 / Step13 / Step14 高级剧本桥接模式。

### 10.1 一键串行跑完整流程

```bash
python dual_workflow_main.py "主题" --advanced-script-engine-root "upstream\video_generate"
```

### 10.2 只生成桥接 bundle

```bash
python advanced_script_main.py "主题" --advanced-script-engine-root "upstream\video_generate"
```

该命令会生成：

- `external_script/bridge_bundle.json`
- `external_script/step14_trace.json`
- `external_script/bridge_report.md`

### 10.3 用现成高级 trace 跳过上游重跑

```bash
python simple_workflow_main.py "复用已有高级 trace" --script-source advanced --advanced-trace "C:\path\03_trace.json"
```

### 10.4 直接消费已有 bridge bundle

```bash
python simple_workflow_main.py --script-source external_bundle --script-bundle "C:\path\bridge_bundle.json"
```

### 10.5 新参数说明

- `--script-source advanced`：调用外部 Step10 / Step12 / Step13 / Step14 高级剧本引擎，再桥接成当前 9 镜头文本轨与音频计划。
- `--script-source external_bundle`：直接消费已有 `bridge_bundle.json`。
- `--advanced-script-engine-root`：外部高级剧本仓库根目录。
- `--advanced-trace`：已有高级 trace 路径；支持 Step12 / Step13 / Step14 输入，传入后优先复用；兼容旧参数 `--step12-trace`。
- `--script-bundle`：已有桥接 bundle 路径。
- `--advanced-script-fallback {isolated,simple,none}`：桥接失败时的回退策略。

### 10.5.1 配置一次后免传路径

你可以把朋友仓库路径写入 `config/config.yaml`：

```yaml
simple_workflow:
  advanced_script:
    engine_root: "C:\\Users\\Administrator\\video_generate\\upstream\\video_generate"
```

配置后，命令可以简化成：

```bash
python dual_workflow_main.py "主题"
python simple_workflow_main.py "主题" --script-source advanced
```

另外，外部高级剧本引擎现在可以直接复用主工作流的 OpenAI key。请在
`upstream/video_generate/.env` 中配置：

```bash
OPENAI_API_KEY=你的_openai_key
STEP12_OPENAI_API_KEY=你的_openai_key
```

当前已兼容两种变量名；推荐至少配置 `OPENAI_API_KEY`。上游 `.env` 已按主工作流 key 写好。

### 10.6 设计边界

- 外部高级剧本仓库负责结构化剧情，不直接负责生图和视频。
- 当前仓库继续负责角色图、九宫格分镜、裁剪、高清化和视频生成。
- 下游只消费 `bridge_bundle.json`，不直接依赖朋友仓库内部 Python 模块。
