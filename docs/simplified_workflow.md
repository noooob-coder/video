# 简化工作流文档（简明版）

## 1. 目标
用最少步骤完成：主题输入 -> 九宫格关键帧 -> 每帧视频 -> 合并成片。

风格基线：全流程默认写实电影实拍（非动漫、非卡通、非插画）。

## 2. 输入参数
- `theme`: 主题（必填）
- `script_source`: `isolated` 或 `simple`（默认 `isolated`）
- `upscale_mode`: `local` / `api` / `skip`（默认 `local`）
- `special_requests`: 特殊要求（可选）
- `with_video`: 默认开启；可用 `--no-video` 关闭
- `optimize_video_prompts`: 默认开启；可用 `--no-optimize-video-prompts` 关闭
- `continuity_tags`: 默认开启；可用 `--no-continuity-tags` 关闭（用于快速回退无标签模式）
- `video_duration`: 固定单镜头时长（可选，整数 4-12）；不传则按镜头内容自动分配时长
- `style`: 可选风格文本；若包含动漫/卡通倾向词，系统会提示并强制保持写实基线
- `prompt_enhancement`: 可选追加增强词；系统默认已常驻 ultra realistic 基线，该参数会在基线上叠加

## 3. 双脚本分离（核心）
简化工作流使用两套文本，不再共用同一份：

- `frame_descriptions`（F1-F9）
- 用途：九宫格生图（静态画面描述）
- 输出文件：`frame_descriptions.txt`

- `video_prompts`（V1-V9）
- 用途：逐帧生成视频（动作/运镜描述）
- 输出文件：`video_prompts_initial.txt`（优化前）与 `video_prompts.txt`（优化后）
- 文本风格：自然语言描述“该镜头在拍什么”（默认以“该镜头拍摄...”开头）

解析稳健性策略（isolated 模式）：
- 优先要求模型输出结构化 JSON：`synopsis` + `frame_script[9]` + `video_script[9]`
- 本地解析优先按 JSON 提取；失败才回退到文本分段解析
- 生图前执行本地门禁：过滤梗概/视频污染行，并将 `frame_descriptions` 本地截断/补齐到 9 条（不额外调用模型）

### FRAME_SCRIPT 最小连续标签（可选但推荐）
- 每条 F 行可在开头添加：
- `【场景:Sx】`：同一场景组标识（如 `S1/S2`）
- `【承接:连续】`：延续上一镜头的朝向、主道具相对位置、主光方向
- `【承接:切场】`：切场，允许重置构图和朝向关系
- 这些标签是控制信息，不应渲染到画面中
- 开关方式：
- 开启（默认）：`--continuity-tags`
- 关闭：`--no-continuity-tags`

兼容保留：
- `descriptions.txt` 仍会输出，内容等于 `frame_descriptions`。

## 4. 视频时长策略
- 自动模式（默认）：不传 `--video-duration`，系统根据每个镜头内容自动分配时长。
- 固定模式：传 `--video-duration N`，每个镜头都用同一时长 `N`。
- 参数约束：`N` 必须是 `[4,12]` 范围内的整数。
- 输出文件：`shot_durations.txt`（每个镜头实际使用时长）。

## 5. 工作流步骤
1. 生成主角参考图（单图多姿态）
2. 生成双脚本（`FRAME_SCRIPT` + `VIDEO_SCRIPT`）
3. 用 `frame_descriptions` 生成 3x3 九宫格
4. 九宫格裁剪为 9 张帧图
5. 帧图高清化（`local`/`api`/`skip`）
6. 基于每张首帧优化 `video_prompts`（可关闭）
7. 分配镜头时长（自动或固定）
8. 用高清帧 + 视频提示词 + 镜头时长逐镜头生成视频并合并

## 6. 输出目录（每次运行一个时间戳目录）
`outputs/simple_workflow/<timestamp>/`

关键文件：
- `main_storyboard.txt`: 原始剧本输出
- `frame_descriptions.txt`: 九宫格脚本
- `video_prompts_initial.txt`: 视频初始脚本
- `video_prompts.txt`: 基于帧优化后的视频脚本
- `shot_durations.txt`: 镜头时长清单
- `grid.png`: 九宫格图（无编号，参与后续裁剪/视频）
- `grid_labeled.png`: 九宫格预览图（带编号，仅用于人工核对）
- `cropped/*.png`: 裁剪后的 9 帧
- `frames/*.png`: 高清帧
- `videos/individual/*.mp4`: 分镜头视频
- `videos/final_video.mp4`: 合并成片

## 7. 运行示例
默认（会生成视频，镜头时长自动分配）：

```bash
python simple_workflow_main.py "一个钢琴家去剧院表演并且获得观众的掌声" --script-source isolated --upscale-mode local -r "强调手持镜头感"
```

固定每镜头 8 秒（合法范围 4-12）：

```bash
python simple_workflow_main.py "一个钢琴家去剧院表演并且获得观众的掌声" --script-source isolated --upscale-mode local --video-duration 8
```

仅生成图片（不生成视频）：

```bash
python simple_workflow_main.py "一个钢琴家去剧院表演并且获得观众的掌声" --script-source isolated --upscale-mode local --no-video
```

## 8. 写实风格约束落点
- 剧本层：`main_storyboard_bridge.py` 的 system prompt 和 user prompt 都强制“写实电影实拍，非动漫/非卡通/非插画”。
- 生图层：`character_reference_generator.py` 与 `grid_generator.py` 的提示词都明确禁止 anime/cartoon/manga/illustration 风格。
- 视频层：`workflow.py` 会对每条视频提示词归一化，补齐“写实电影实拍质感，避免动漫或卡通化表现”约束。
- CLI 层：`simple_workflow_main.py` 若检测到动漫倾向关键词，会提示并自动附加写实硬约束。

## 9. 九宫格生图 120 字符截断说明
- 截断只发生在九宫格输入（`grid_generator.py`），用于控制单次生图总提示词长度，避免 9 格描述过长导致模型忽略后半段信息。
- 这不会影响视频提示词主链路：视频使用的是 `video_prompts`（含优化前后版本），不是九宫格的 120 字截断文本。
- 如果后续实测发现信息不够，可把上限调高（如 150/180）并做 A/B 对比。

## 10. 为什么视频里不会再出现编号
- 用于后续流程的是不带编号的 `grid.png`，裁剪与视频首帧都来自它。
- `grid_labeled.png` 仅作为人工核对镜头顺序的预览图，不参与视频生成链路。
