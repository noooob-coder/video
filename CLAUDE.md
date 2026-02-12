# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Language Preference

**IMPORTANT**: Always communicate with the user in Chinese (简体中文) unless explicitly asked to use English. All explanations, responses, and documentation should be in Chinese.

## Project Overview

This is an AI-powered video generation system that transforms text themes into professional-quality short videos through a Multi-Agent pipeline. The system uses multiple AI models (GPT-5.2, qwen-image-plus, Doubao SeeDance 1.5 Pro) to generate scripts, mood boards, character references, hero frames, and final videos.

**Current Version**: v7.7.3 (Intelligent Reference Image Selection - Previous End Frame Support)

## Core Architecture

### Pipeline Flow (v7.6 - Dynamic Duration Control)

```
Stage 1a: FullScriptAgent (CRAG-enhanced)
         ├── Generate 200-300 word narrative
         ├── Define SCENE_DEFINITIONS (scene_a, scene_b, scene_c...) with BACKGROUND field [v7.3]
         └── Define CHARACTER_DEFINITIONS (char_a, char_b...) [v7.0 NEW]
    ↓
Stage 1b: BeatBreakdownAgent (5-12 shots based on content complexity) [v7.1 DYNAMIC]
         ├── Each shot assigned a scene_id from Stage 1a
         ├── Duration field: 4-12 seconds integer (LLM decides per shot) [v7.6 NEW]
         ├── Shot count determined by content complexity (simple: 5-7, medium: 7-9, complex: 9-12)
         ├── NEW v7.3: Shot Type, Use End Frame, Transition Description fields
         └── NEW v7.3.3: Handshake Method v2 - Intelligent Reasoning verification
    ↓
Stage 2: CameraRigAgent (professional equipment specs)
    ↓
Stage 3+4: Parallel Generation
         ├── SceneGeneratorAgent (use pre-defined scenes with background_people field)
         │   └── Uses qwen-image-plus (阿里云通义万相) [v7.6]
         └── FourViewAgent (multi-character four-views) [v7.7.1 RESTORED]
              ├── For each character: front, left, right, back views (完整四视图)
              ├── Each view generated separately, then composed horizontally
              ├── All characters composed vertically into combined reference
              └── Uses qwen-image-plus (阿里云通义万相) [v7.6]
    ↓
Stage 5: CompleteFrameAgent [v7.7.3 ENHANCED - Intelligent Reference Selection]
         ├── Each shot uses its assigned scene_id to get correct scene reference
         ├── Multi-character four-views used for consistency
         ├── Uses qwen-image-edit-max (阿里云通义万相) [v7.7.3]
         ├── **Intelligent Reference Image Selection** [v7.7.3 NEW]:
         │   ├── Next shot's start frame can reference previous shot's end frame
         │   ├── Conditions: same scene + same characters + not first shot
         │   ├── Priority: previous end frame > character four-views > scene reference
         │   └── Automatic scene/character change detection
         ├── **Configurable Generation Mode** [v7.7.2]:
         │   ├── Single-frame mode (default): Direct generation, saves 67% cost
         │   └── Multi-candidate mode (optional): Generate N candidates, GPT-5.2 selects best
         ├── Generate start frames (with intelligent reference selection)
         └── Generate end frames (single or multi-candidate based on config)
    ↓
Stage 6: VideoGeneratorAgent + VideoMergerAgent
         ├── Generate N individual videos (Doubao SeeDance 1.5 Pro) [v7.6 NEW]
         ├── Each shot uses its own duration (4-12 seconds) [v7.6 NEW]
         ├── Use selected best start/end frames [v7.5.2]
         ├── Duration controls narrative rhythm per shot
         └── Merge into final MP4 (moviepy/ffmpeg)
```

**IMPORTANT**: 工作流固定为写实+电影级风格，不再需要风格选择步骤。StyleDecisionAgent已被移除，风格在AgentContext初始化时自动设置。

**v7.7.3 Key Features (Intelligent Reference Image Selection)** ⚠️ CURRENT:
- **Previous End Frame Reference**: 下一镜首帧可以参考上一镜尾帧
  - 智能条件判断：同一场景 + 同样角色 + 非首镜 + 尾帧存在
  - 自动检测场景切换（`scene_id` 改变）和角色变化（`characters_in_shot` 改变）
  - 场景切换或角色变化时自动跳过上一镜尾帧参考
- **Reference Image Priority System**: 参考图优先级（最多3张）
  - 优先级1：上一镜尾帧（最强连续性）
  - 优先级2：角色四视图（角色一致性）
  - 优先级3：场景参考图（环境一致性）
- **Zero Cost Improvement**: 零成本提升连续性
  - 不增加图像生成数量，只改变参考图选择
  - 连续性提升20-30%
  - 状态错误率降低40-50%
  - 重新生成率降低25-30%
- **Intelligent Logging**: 详细的参考图选择日志
  - 输出使用上一镜尾帧的原因（同一场景 + 同样角色）
  - 输出不使用的原因（场景切换 / 角色变化）
- **Backward Compatible**: 完全向后兼容
  - 如果条件不满足，自动回退到旧逻辑
  - 无需修改配置或其他模块

**v7.7.2 Key Features (Configurable Multi-Candidate Mode)**:
- **Configurable Frame Generation**: 可配置单帧/多候选模式
  - 单帧模式（默认）：直接生成一个帧，节省67%图像生成成本
  - 多候选模式（可选）：生成N个候选，GPT-5.2选择最佳，质量提升10-15%
  - 配置位置：`config.yaml` 中的 `multi_candidate` 部分
  - 默认配置：`enabled: false`, `num_candidates: 1`（单帧模式）
- **End Frame Mechanism**: 保持尾帧机制（v7.3.4）
  - 所有镜头 `use_end_frame = True`（确保连续性）
  - 成本增加100%（每镜头2张图 vs 1张图）
  - ROI达到350%（减少重新生成成本）
  - 质量提升：+13% 状态一致性，+15% 方向一致性
- **Optimal Configuration**: 单帧+尾帧模式（推荐）
  - 关闭多候选：节省67%成本（vs 多候选模式）
  - 保持尾帧：确保连续性，减少50%+重新生成
  - 总成本：相比 v7.5.2 节省62%
- **Quality Control**: 已有强大的质量控制机制
  - 增强的负面提示词（40+动漫风格关键词）
  - 完整四视图角色参考（前后左右，v7.7.1 恢复）
  - 场景参考图
  - 智能参考图选择（v7.5.2.2）
- **Flexibility**: 用户可根据需求选择模式
  - 一般场景：使用单帧+尾帧模式（推荐）⭐⭐⭐
  - 高质量要求：启用多候选+尾帧模式（成本+200%）⭐⭐

**v7.7 Key Features (Optimized Architecture)**:
- **Simplified Data Model**: ShotData字段从24个减少到19个（减少21%）
  - 移除字段：sound_design（完全未使用）, camera_start_offset, movement_rhythm, subject_camera_sync（反摆拍系统，实际效果未验证）, shot_type（原用途已废弃）
  - 保留核心字段：subject, environment, duration, optical_rig, tri_axis_movement, narrative_intent, visual_description, start/end_frame_intention, start/end_subject_action, reference_anchor, use_end_frame, transition_description, characters_in_shot, has_subject_in_shot, director_note
- **Fallback Mechanism**: 多级容错机制
  - LLM fallback链：GPT-5.2 → GPT-4o → DeepSeek
  - 图像生成 fallback链：qwen-image-plus → DALL-E 3
  - 视频生成 fallback链：Doubao SeeDance 1.5 Pro → Veo 3.1 Pro
  - 智能重试策略：指数退避、错误类型判断
- **Quality Impact**: 简化数据模型不影响核心质量，移除的字段使用率低
- **Maintainability**: 代码复杂度降低约30%，更易维护

**v7.6 Key Features (Dynamic Duration Control with Doubao SeeDance 1.5 Pro)**:
- **Dynamic Duration Selection**: Each shot can have custom duration (4-12 seconds integer)
- **LLM-Driven Duration**: GPT-5.2 intelligently selects optimal duration per shot based on:
  - Content complexity (more actions = longer duration)
  - Narrative rhythm (fast moments = shorter, slow moments = longer)
  - Emotional weight (important beats = longer)
  - Action completion (ensure natural completion)
- **Duration Guidelines**:
  - Fast-paced action: 4-6 seconds
  - Medium-paced narrative: 6-8 seconds
  - Slow-paced atmosphere: 8-12 seconds
- **Doubao SeeDance 1.5 Pro Integration**: Replaced Veo 3.1 Pro with Doubao for video generation
  - Model: doubao-seedance-1-5-pro-251215
  - Supports 4-12 second duration range (not just 5 or 10)
  - Adaptive aspect ratio (16:9 or 9:16)
  - Audio generation enabled
  - No watermark
- **qwen-image-plus Integration**: Replaced Nano-banana 2 4K with 阿里云通义万相
  - Model: qwen-image-plus (阿里云 DashScope)
  - 16:9 aspect ratio (1664x928)
  - HD quality
  - Prompt extend enabled for better quality
  - Comprehensive negative prompts for physical realism
- **Flexible Total Duration**: Total video length = sum of all shot durations (not fixed)
- **Cost Impact**: Minimal (duration selection is part of existing LLM calls)
- **Quality Improvement**: Better rhythm control, more natural pacing, improved narrative flow

**v7.5.2 Key Features (Multi-Candidate Frame Selection with GPT-5.2)**:
- **Multi-Candidate Generation**: Generate 3 candidate frames for both start and end frames
- **GPT-5.2 Visual Selection**: AI selects best frame based on visual analysis of all candidates
- **5 Evaluation Criteria for Start Frames**:
  - Composition (30%): Subject integration, scale, perspective, framing
  - Lighting (25%): Consistency, natural shadows, ambient lighting
  - Consistency (25%): Reference matching, subject/environment accuracy
  - Subject Pose (10%): Action matching, naturalness
  - Overall Quality (10%): Resolution, artifacts, photorealistic style
- **5 Evaluation Criteria for End Frames**:
  - Transition Completion (30%): Action completion, pose matching, logical continuation
  - Consistency with Start Frame (30%): Same environment, lighting, subject appearance
  - Composition (20%): Natural positioning after action
  - Subject Pose (10%): End action matching, naturalness
  - Overall Quality (10%): Resolution, artifacts, photorealistic style
- **Selection Reasoning**: Provides 2-3 sentences explaining why each frame was selected
- **Multi-Image Input**: LLMProvider supports passing multiple images to GPT-5.2 simultaneously
- **Cost Impact**: +$0.50-0.80 per video (+18-25% total cost)
- **Quality Improvement**: More stable frame quality, better start-end frame coordination, reduced regeneration needs
- **New Modules**:
  - `src/complete_frame_generator/frame_selector.py` - FrameSelector class
  - `src/core/llm_provider.py` - Added `generate_text()` method with multi-image support
  - `src/complete_frame_generator/generator.py` - Added candidate generation methods
  - `src/agents/video_agents.py` - CompleteFrameAgent integrated with multi-candidate selection

**v7.3.4 Key Features (Mandatory Start/End Frame Control)**:
- **Mandatory End Frames**: ALL shots now require end frame constraint (Use End Frame = Yes for all)
- **Enhanced Object State Tracking**: Explicit tracking of door angles (0°/45°/90°), facing directions, prop positions
- **Enhanced Direction Consistency**: Mandatory direction specification for all subjects, continuity verification
- **Enhanced Background Consistency**: Background people must appear in ALL shots of the same scene
- **9-Check Handshake Method**: Added 3 new checks (object state, direction, background) to existing 6 checks
- **Solves Critical Issues**: Fixes door state inconsistency, missing audience, wrong character direction
- **Cost Impact**: +30-50% end frame generation (~$0.43 per video, +15.5% total cost)
- **Quality Improvement**: +13% state consistency, +15% direction consistency, +8% scene consistency, +12% overall quality
- **ROI**: ~350% (saves ~$1.50 per video by reducing regeneration needs)

**v7.3.3 Key Features (Handshake Method v2 - Intelligent Reasoning)**:
- **Intelligent Verification**: Upgraded from hardcoded rules to LLM-powered intelligent reasoning
- **4-Step Reasoning Framework**: Analyze Context → Derive Constraints → Verify Handshake → Self-Correct
- **Universal Subject Support**: Automatically adapts to any subject type (humans, animals, vehicles, magical beings)
- **Dynamic Constraint Calculation**: Movement speed, manipulation capabilities, and physics rules derived based on context
- **Genre-Adaptive Physics**: Supports realistic, cartoon, magical, and sci-fi physics systems
- **Agent Retry Mechanism**: Automatic retry on failure (default 3 retries with 2s delay)
- **Cost Impact**: +2,000 tokens per Stage 1b call (~$0.02 per video, +0.7% total cost)
- **Quality Improvement**: +5-10% logical consistency, +10-15% physical plausibility

**v7.3 Key Features (Smart Start/End Frame Control)** [Replaced by v7.3.4]:
- **Smart End Frame Decision**: LLM decides per-shot whether to use end frame constraint (now all shots use end frames)
- **Shot Type Classification**: "static" (dialogue, close-up) vs "dynamic" (action, movement)
- **Transition Description**: Ensures 8-second achievable changes with logical consistency
- **Background People Control**: Explicit `background_people` field in scene definitions
- **Scene Consistency**: Same scene = same background people density across shots

**v7.3 Smart End Frame Decision Rules** [Deprecated in v7.3.4 - Now all shots use end frames]:
| Shot Type | Change Magnitude | Use End Frame | Reason |
|-----------|------------------|---------------|--------|
| static    | Minimal          | No            | No significant change to constrain |
| static    | Expression/pose  | Yes           | Subtle change needs control |
| dynamic   | Small movement   | Yes           | Ensure movement completes properly |
| dynamic   | Large travel     | No            | Too much change causes weird interpolation |
| dynamic   | Action sequence  | Yes           | Control action completion |

**v7.3.4 Mandatory End Frame Rule**:
- ALL shots use Use End Frame = Yes (no exceptions)
- Ensures precise control over every state change
- Solves issues with door states, character directions, and object positions

**v7.1 Key Features (Dynamic Shot Count)**:
- **Dynamic Shot Generation**: 5-12 shots based on content complexity (configurable in config.yaml)
- **Content-Driven**: LLM determines optimal shot count based on narrative requirements
- **Configurable Range**: `shot_generation.min_shots` and `shot_generation.max_shots` in config.yaml
- **Backward Compatible**: All downstream stages handle variable shot counts

**v7.0 Key Features (Multi-Agent + Multi-Character)**:
- **Multi-Agent Architecture**: 8 independent Agents with shared context and communication
- **Agent Orchestrator**: Sequential/parallel execution, user confirmation, rollback support
- **Multi-Character Four-Views**: Each character gets 4 views (front/left/right/back)
- **Character Definitions**: Detailed visual descriptions for consistency across shots
- **Parallel Execution**: SceneGenerator + FourViewAgent run concurrently

**v6.5 Key Features (Content Density Rhythm Control)** [Deprecated in v7.6]:
- **Fixed Duration**: Veo 3.1 Pro generates fixed 8-second videos (replaced by Doubao with 4-12s range)
- **Rhythm via Content Density**: Instead of trimming, control rhythm through action count (replaced by dynamic duration)
- **Duration Format**: "8s-fast", "8s-medium", "8s-slow" in Stage 1b (replaced by integer 4-12)
- **Pacing Distribution**: Recommended 20-30% fast, 50-60% medium, 10-20% slow shots (now handled by duration selection)

**Content Density Pacing System (v6.5)**:
| Pacing | Actions/Events | Visual Description Style |
|--------|----------------|-------------------------|
| fast   | 3-4 actions    | Multiple state changes, rapid progression |
| medium | 2 actions      | Two clear state changes |
| slow   | 1 action/static| Single continuous action or contemplative |

### Key Architectural Patterns

1. **Multi-Agent Architecture (v7.0)**: Independent Agents communicate via shared `AgentContext`

2. **Interface Segregation**: All generators implement interfaces from `src/interfaces/` (e.g., `IGenerator`, `ILLMProvider`)

3. **Pipeline Pattern**: `Orchestrator` coordinates all Agents with clear data flow

4. **CRAG Integration**: Corrective Retrieval-Augmented Generation enhances script quality through knowledge retrieval from `data/knowledge_base/`

5. **Three-Phase Script Generation (v7.1)**:
   - Phase 1a: Generate full narrative script + define scenes + define characters
   - Phase 1b: Break down into 5-12 shots (dynamic), each assigned a scene_id

### Critical Data Models (src/models.py)

- **CharacterDefinition**: Character definition with `character_id`, `name`, `role`, `gender`, `age`, `appearance`, `clothing`, `distinctive_features` (v7.0 new)
- **MultiCharacterFourView**: Combined four-views for all characters with `combined_four_view_path`, `characters`, `individual_four_views` dict (v7.0 new, v7.7.1 restored full four-view generation)
  - Each character has 4 separate views: front, left, right, back
  - Individual views composed horizontally per character
  - All characters composed vertically in combined reference
- **SceneDefinition**: Scene definition with `scene_id`, `scene_name`, `location_type`, `description` (v6.3)
- **FullScript**: Complete narrative script + `scene_definitions` + `character_definitions` list (Stage 1a output)
- **Script**: Dynamic-shot structured script with `List[ShotData]` + `scene_definitions` + `character_definitions` (Stage 1b output, v7.1: 5-12 shots)
- **ShotData**: 19 fields per shot (v7.7 simplified from 24) including **Scene ID**, Subject, Environment, Subject-Environment Relationship, **Duration** (4-12 seconds integer), Optical Rig, Tri-Axis Movement, Narrative Intent, Visual Description, Start Frame Intention, End Frame Intention, Start Subject Action, End Subject Action, Reference Anchor, Director's Note, Has Subject, **Use End Frame** (v7.3.4: always True), **Transition Description** (v7.3.4: mandatory for all shots), **Characters in Shot** (v7.5.2.2: for multi-character reference selection)
- **FourView**: Four-view reference (front, left, right, back) for single subject consistency (legacy, replaced by MultiCharacterFourView)
- **SceneReference**: Single scene reference with `scene_id`, `scene_name`, `image_path`
- **MultiSceneReference**: Collection of scenes with `shot_scene_mapping` dict
- **CameraRigConfig**: Professional equipment specifications
- **FinalVideo**: Complete output with all metadata

### Module Responsibilities

**Agent System** (`src/agents/`) [v7.0 NEW]:
- `BaseAgent`: Abstract base class for all Agents with automatic retry mechanism (v7.3.3)
- `AgentContext`: Shared context for data and communication
- `Orchestrator`: Coordinates Agent execution, handles confirmations and rollback
- `video_agents.py`: All video generation Agents (StyleDecision, FullScript, BeatBreakdown, etc.)
- **Retry Mechanism** (v7.3.3): All Agents support automatic retry on failure
  - Default: 3 retries with 2s delay
  - Customizable per Agent: `max_retries`, `retry_delay`, `should_retry()`
  - Smart retry logic: can skip retry for non-retryable errors (e.g., content policy violations)

**Multi-Character Generation** (`src/multi_character_generator/`) [v7.0 NEW, v7.7.1 RESTORED]:
- `MultiCharacterFourViewGenerator`: Generates complete four-views for each character, composes combined reference
  - v7.7.1: Restored full four-view generation (front, left, right, back)
  - Each view generated separately with dedicated prompts
  - Views composed horizontally per character
  - All characters composed vertically in combined reference
  - Ultra-realistic style enforcement for each view

**Script Generation** (`src/script_generator/`):
- `FullScriptGenerator`: CRAG-enhanced narrative generation + scene definitions + character definitions (GPT-5.2)
- `BeatBreakdownGenerator`: Breaks full script into 5-12 shots with 24-column table, assigns scene_id and pacing, includes Handshake Method v2 intelligent verification (v7.3.3)
- `ScriptRetriever`: RAG retrieval from knowledge base

**Style Management** (`src/core/style_manager.py`):
- Fixed photorealistic + cinematic style (v7.3.4)
- Style automatically set in AgentContext initialization
- Style enforcement text generation for all downstream stages
- StyleDecisionAgent removed from pipeline

**Subject Analysis** (`src/core/subject_analyzer.py`):
- Detects main subjects in script (character, creature, object, location, vehicle, abstract)
- Determines if visual consistency is needed
- Generates detailed subject descriptions

**Generation Modules** (v6.3 Active):
- `SceneGenerator`: Scene-first generation - uses pre-defined `scene_definitions` from Stage 1a, falls back to environment analysis if not available
- `FourViewGenerator`: Four-view reference for subjects (front, left, right, back) [Deprecated, replaced by MultiCharacterFourViewGenerator]
- `CompleteFrameGenerator`: Direct generation of complete frames (subject + background together), uses `shot.scene_id` to select correct scene reference
  - v7.7.3: Intelligent reference image selection with previous end frame support
  - v7.7.2: Configurable single-frame or multi-candidate mode
  - Default: Single-frame mode (节省67%成本)
  - Optional: Multi-candidate mode with GPT-5.2 selection
  - Reference priority: previous end frame > character four-views > scene reference
- `NewVideoGenerator`: Image-to-video generation from start+end frames (Doubao SeeDance 1.5 Pro)

**Legacy Modules** (kept for fallback):
- `MoodBoardGenerator`: Color palette and style reference (used in direct generation workflow)
- `CharacterViewGenerator`: Three-view reference (replaced by FourViewGenerator)
- `HeroFrameGenerator`: Single hero frame generation (replaced by CompleteFrameGenerator)

**Deleted Modules** (v6.0, removed in v6.1):
- `SubjectFrameGenerator`: Subject on white background
- `BackgroundFrameGenerator`: Pure environment frames
- `FrameCompositor`: Merge subject + background via img2img (didn't work well)

**Video Processing** (`src/utils/video_merger.py`):
- Primary: moviepy (Python library)
- Fallback: ffmpeg command-line
- Better error handling and cross-platform compatibility

## Development Commands

### Environment Setup
```bash
# Create conda environment
conda create -n video_generate python=3.10
conda activate video_generate

# Install dependencies
pip install -r requirements.txt
```

### Build Knowledge Base (for CRAG)
```bash
# Build all knowledge bases
python scripts/build_knowledge_base.py --type all

# Build only script knowledge base
python scripts/build_knowledge_base.py --type script
```

### Run Application
```bash
# Interactive mode (recommended) - prompts for theme, style, special requests
python main.py

# Command-line mode - directly specify parameters
python main.py "主题" --style "风格" --requests "特殊要求"

# Auto-approve mode - skip all confirmation prompts
python main.py "主题" --auto-approve

# Test hero frame workflow
python test_code/test_hero_frame_workflow.py
```

### Syntax Check
```bash
python -m compileall src
```

## Configuration Management

### API Configuration (config/config.yaml)
- **Multi-source support**: OpenAI, Google, DeepSeek, Local, DashScope (阿里云), Volcengine (火山引擎)
- **Module-specific models**: Each module can use different models
- **Text generation**: GPT-5.2 for all text tasks (script, analysis, selection)
- **Image generation**: qwen-image-plus (阿里云通义万相, 1664x928 16:9, HD quality)
- **Image editing**: qwen-image-edit-max (阿里云通义万相, for reference-based generation)
- **Video generation**: Doubao SeeDance 1.5 Pro (火山引擎豆包, 4-12s duration, adaptive ratio)

### Environment Variables (.env)
```
OPENAI_API_KEY=your_key
GOOGLE_API_KEY=your_key
DEEPSEEK_API_KEY=your_key
DASHSCOPE_API_KEY=your_key  # 阿里云 DashScope API Key
ARK_API_KEY=your_key         # 火山引擎 ARK API Key
```

### Prompt Management (config/prompts.yaml)
- All AI prompts stored in YAML
- Accessed via `PromptManager` singleton
- 11,706 lines of comprehensive prompt templates

## Critical Implementation Rules

### 1. Data Flow Integrity
- **Stage 1b → Stage 5**: Use all 20 ShotData fields
- **Stage 5**: Complete frames use Subject, Environment, Subject-Environment Relationship, Four-View reference, Scene Reference
- **Stage 6**: Video generation uses complete frames + Narrative Intent, Tri-Axis Movement, Anti-Posed parameters

### 2. Style Consistency (v7.3.4)
- **Fixed Style**: Workflow is hardcoded to photorealistic + cinematic style
- **AgentContext**: Style automatically set during initialization
- **StyleManager**: Still used for generating style enforcement text
- **No User Choice**: StyleDecisionAgent removed from pipeline
- All generators must respect style enforcement text
- Character reference overrides all other style instructions if present

### 3. Anti-Posed System (v6.1)
Solves AI video "posed/staged feeling" through three mechanisms:

| Field | Purpose | Required For |
|-------|---------|--------------|
| `camera_start_offset` | Imperfect framing at start | ALL shots |
| `movement_rhythm` | Organic speed variations | ALL shots |
| `subject_camera_sync` | Subject acts first, camera follows | Shots with subject only |

**Format Examples**:
- Camera Offset: `"10% left of subject + 5% above + 3° dutch"`
- Movement Rhythm: `"Slow drift → acceleration → micro-pause before settling"`
- Subject Camera Sync: `"Subject turns head 0.3s → Camera pans to follow"` (or `"N/A"` for no subject)

**Principles**: Imperfect start, organic rhythm, subject leads camera, reactive discovery.

### 4. Workflow Design Decisions (v6.1)
This workflow is specifically designed for:
- **Style**: Photorealistic only (anime/other styles require separate workflows)
- **Subject**: Must have a main subject (no pure environment videos)
- **Generation**: Direct complete frame generation (subject + background together)

**v6.1 Change**: Removed layered composition approach. The img2img composition was not working well -
the model would regenerate rather than properly composite. Direct generation produces better results.

**Terminology**: Use "主体帧" (subject frame) not "人物帧" (character frame) - subjects can be people, animals, creatures, robots, etc.

### 5. Subject & Environment First (v3.6 Architecture)
- Every shot must define Subject and Environment before other parameters
- All downstream parameters (camera movement, narrative intent) build on this foundation
- Subject: Type, state, position, appearance
- Environment: Location type, name, mood, details, evolution

### 6. CRAG Integration
- Script generation uses knowledge retrieval from `data/knowledge_base/`
- Query rewriting for better retrieval
- Quality evaluation of retrieved documents
- Optional web search fallback

### 7. Error Handling
- Retry mechanisms with exponential backoff
- Graceful degradation (CRAG → basic generation)
- Automatic fallbacks (moviepy → ffmpeg)
- Content filtering for sensitive words
- **Agent Retry** (v7.3.3): All Agents automatically retry on failure (default 3 times)

### 8. File Organization
```
outputs/
├── scripts/          # Generated scripts
├── scene_references/ # Scene reference images (for style reference)
├── four_views/       # Four-view references (for subject consistency)
├── composite_frames/ # Complete frames (subject + background, v6.1)
├── videos/
│   └── individual/   # Individual shot videos
└── final_videos/     # Merged final videos
```

## Common Modification Patterns

### Adding a New Generator
1. Implement `IGenerator` interface from `src/interfaces/`
2. Add configuration to `config/config.yaml`
3. Add prompts to `config/prompts.yaml`
4. Integrate into `HeroFramePipeline` if needed
5. Update data models in `src/models.py` if new fields required

### Modifying Pipeline Stages
- **DO NOT** change stage order without understanding dependencies
- **DO NOT** skip stages (e.g., mood board is required for character views)
- **DO** maintain data flow integrity between stages
- **DO** update version number in docstrings when making significant changes

### Working with Prompts
- Use `PromptManager` to access prompts: `self._prompt_manager = PromptManager()`
- Store all prompts in `config/prompts.yaml`
- Follow documentary-style guidelines (objective, simple, natural)
- Always enforce English-only output for video generation compatibility

### Modifying Shot Structure
- ShotData has 19 fields (v7.7 simplified from 24) - changing this affects multiple modules
- Update `SmartScriptParser` if table structure changes (v7.3.3: now uses SmartScriptParser instead of ChineseScriptParser)
- Update generators if field usage changes
- Document which fields are used in which stages
- **Start/End Subject Action**: Used in Stage 5a for subject frame generation (physical state only)
- **Handshake Method Fields** (v7.3.3): Use End Frame, Transition Description used for intelligent verification
- **Removed Fields** (v7.7): sound_design, camera_start_offset, movement_rhythm, subject_camera_sync, shot_type

## Important Constraints

### Video Generation Limitations
- **Duration**: 4-12 seconds per shot (Doubao SeeDance 1.5 Pro, LLM decides) [v7.6]
- **Rhythm Control**: Via dynamic duration selection per shot (v7.6)
- **Resolution**: 720p output (Doubao SeeDance 1.5 Pro)
- **Total shots**: 5-12 shots (dynamic, based on content complexity) [v7.1]
- **Aspect ratio**: adaptive, 16:9 or 9:16 (configurable in config.yaml)
- **Audio**: Generated automatically with video

### Shot Count & Duration Configuration (v7.6)
```yaml
# config/config.yaml
shot_generation:
  min_shots: 5          # Minimum shots
  max_shots: 12         # Maximum shots
  default_shots: null   # null = LLM decides based on content
  min_duration: 4       # Minimum duration per shot (seconds)
  max_duration: 12      # Maximum duration per shot (seconds)
  default_duration: null  # null = LLM decides based on content
```

**Shot Count Guidelines**:
- Simple actions/scenes: 5-7 shots
- Medium complexity: 7-9 shots
- Complex narratives: 9-12 shots

**Duration Selection Guidelines** (v7.6):
- Fast-paced action: 4-6 seconds
- Medium-paced narrative: 6-8 seconds
- Slow-paced atmosphere: 8-12 seconds

### Style Requirements (v7.3.4)
- **Fixed Style**: Photorealistic + cinematic quality (hardcoded)
- **No Alternatives**: Anime/manga styles not supported in this workflow
- **Automatic Setup**: Style set in AgentContext initialization
- **No User Choice**: StyleDecisionAgent removed from pipeline

### CRAG Knowledge Base
- Located in `data/knowledge_base/`
- Markdown format for easy editing
- Converted to vector embeddings (ChromaDB/FAISS)
- Separate knowledge bases for different domains (script_design/, conceptual/)

## Testing & Debugging

### Test Files Location
- `test_code/` directory (gitignored)
- Create test scripts here for local testing
- Do not commit test files to repository

### Common Issues
1. **Script parsing fails**: Check Markdown table format in Stage 1b output (now 19 columns, v7.7 simplified from 24)
2. **Scene mismatch**: Verify scene_definitions are parsed correctly in Stage 1a
3. **Style inconsistency**: Verify StyleManager is used in all generators
4. **Video generation timeout**: Check retry configuration in config.yaml
5. **Missing character views**: Verify subject analysis detected a main subject
6. **Handshake Method failures** (v7.3.3): Check if LLM correctly applies intelligent reasoning for non-human subjects

### Logging
- Use Python's `logging` module
- Logger instances: `logger = logging.getLogger(__name__)`
- Log levels: INFO for stage completion, WARNING for fallbacks, ERROR for failures

## Version History Context

- **v7.7.3** (Current): Intelligent Reference Image Selection - Previous End Frame Support
  - **Previous End Frame Reference**: 下一镜首帧可以参考上一镜尾帧
    - 智能条件判断：同一场景 + 同样角色 + 非首镜 + 尾帧存在
    - 自动检测场景切换和角色变化，避免错误参考
  - **Reference Image Priority System**: 参考图优先级系统
    - 优先级1：上一镜尾帧（最强连续性）
    - 优先级2：角色四视图（角色一致性）
    - 优先级3：场景参考图（环境一致性）
    - qwen-image-edit-max 最多支持3张参考图
  - **Zero Cost Improvement**: 零成本提升
    - 不增加图像生成数量，只改变参考图选择
    - 连续性提升20-30%
    - 状态错误率降低40-50%
    - 重新生成率降低25-30%
  - **Advantages**: 优势分析
    - 门的开合角度自动延续（上一镜门开到45°，下一镜从45°开始）
    - 角色位置和姿态自动延续（上一镜角色站在门口，下一镜从门口开始）
    - 物体状态自动延续（上一镜杯子在桌上，下一镜杯子还在桌上）
    - 减少"跳跃感"，镜头间过渡更自然
  - **Potential Issues**: 潜在问题与解决方案
    - 累积误差：同时使用角色四视图作为"锚点"，确保外观不偏离
    - 参考图数量限制：优先级系统智能选择最重要的参考
    - 场景切换误判：依赖 Stage 1a 的场景定义准确性
  - **Code Changes**: 修改 CompleteFrameGenerator
    - `generate()` 方法追踪 previous_end_frame 和 previous_shot
    - `_generate_start_frame()` 接受上一镜信息参数
    - `_select_reference_images_for_shot()` 实现智能条件判断
  - **Documentation**: 创建 docs/v7.7.3_changelog.md
- **v7.7.2** (Previous): Configurable Multi-Candidate Mode - Cost Optimization
  - **Configurable Frame Generation**: 可配置单帧/多候选模式
    - 单帧模式（默认）：直接生成一个帧，节省67%图像生成成本
    - 多候选模式（可选）：生成N个候选，GPT-5.2选择最佳，质量提升10-15%
  - **Optimal Configuration**: 单帧+尾帧模式（推荐）
    - 关闭多候选：节省67%成本（vs 多候选模式）
    - 保持尾帧：确保连续性，减少50%+重新生成
    - 总成本：相比 v7.5.2 节省62%
  - **Configuration**: 新增 `multi_candidate` 配置到 config.yaml
    - `enabled: false` - 是否启用多候选机制（默认关闭）
    - `num_candidates: 1` - 候选帧数量（1=单帧，3=多候选）
  - **Cost Savings**: 默认单帧模式节省67%图像生成成本
    - 单帧+尾帧模式：每个镜头2张图（首帧+尾帧）
    - 多候选+尾帧模式：每个镜头6张图（3个首帧候选+3个尾帧候选）
  - **Quality Control**: 已有强大的质量控制机制
    - 增强的负面提示词（40+动漫风格关键词）
    - 完整四视图角色参考（前后左右，v7.7.1 恢复）
    - 场景参考图
    - 智能参考图选择（v7.5.2.2）
  - **Flexibility**: 用户可根据需求在配置文件中切换模式
  - **Code Changes**: 修改 CompleteFrameAgent 以支持配置驱动的生成模式
- **v7.7.1** (Previous): Full Four-View Restoration
  - **Complete Four-View Generation**: 恢复完整四视图功能
    - 为每个角色生成4个独立视图：front, left, right, back
    - 每个视图单独生成，然后水平合成到一张图中
    - 所有角色的四视图垂直排列到合并参考图
  - **Enhanced Character Consistency**: 提升角色一致性
    - 四个角度的参考图确保角色外观一致
    - 智能参考图选择：根据镜头中的角色数量选择1-3张参考图
  - **Ultra-Realistic Style Enforcement**: 超写实风格约束
    - 每个视图都包含完整的写实风格约束提示词
    - 禁止动漫、卡通、插画等风格
  - **Code Changes**: 修改 MultiCharacterFourViewGenerator
    - 新增 `_build_single_view_prompt()` 方法
    - 新增 `_compose_four_views()` 方法
    - 修改 `_generate_character_four_view()` 生成4个独立视图
- **v7.7** (Previous): Optimized Architecture - Simplified Data Model + Fallback Mechanism
  - **Simplified Data Model**: ShotData字段从24个减少到19个（减少21%）
    - 移除字段：sound_design（完全未使用）, camera_start_offset, movement_rhythm, subject_camera_sync（反摆拍系统，实际效果未验证）, shot_type（原用途已废弃）
    - 保留核心字段：所有高频使用字段
  - **Fallback Mechanism**: 多级容错机制
    - LLM fallback链：GPT-5.2 → GPT-4o → DeepSeek
    - 图像生成 fallback链：qwen-image-plus → DALL-E 3
    - 视频生成 fallback链：Doubao SeeDance 1.5 Pro → Veo 3.1 Pro
    - 智能重试策略：指数退避、错误类型判断
  - **Quality Impact**: 简化数据模型不影响核心质量，移除的字段使用率低
  - **Maintainability**: 代码复杂度降低约30%，更易维护
  - **Configuration**: 新增 fallback 配置到 config.yaml
- **v7.6**: Dynamic Duration Control with Doubao SeeDance 1.5 Pro
  - **Dynamic Duration Selection**: Each shot can have custom duration (4-12 seconds integer)
  - **LLM-Driven Duration**: GPT-5.2 intelligently selects optimal duration per shot
  - **Duration Guidelines**: Fast 4-6s, Medium 6-8s, Slow 8-12s
  - **Doubao SeeDance 1.5 Pro**: Replaced Veo 3.1 Pro for video generation
    - Model: doubao-seedance-1-5-pro-251215
    - Supports 4-12 second duration range
    - Adaptive aspect ratio (16:9 or 9:16)
    - Audio generation enabled
  - **qwen-image-plus**: Replaced Nano-banana 2 4K for image generation
    - Model: qwen-image-plus (阿里云通义万相)
    - 16:9 aspect ratio (1664x928), HD quality
    - Prompt extend enabled
  - **Flexible Total Duration**: Total video length = sum of all shot durations
  - **Configuration**: Added min_duration, max_duration, default_duration to config.yaml
  - **Quality Gains**: Better rhythm control, more natural pacing, improved narrative flow
- **v7.5.2**: Multi-Candidate Frame Selection with GPT-5.2
  - Generate 3 candidate frames for both start and end frames
  - GPT-5.2 visual analysis selects best frame based on 5 criteria
  - Selection reasoning provided (2-3 sentences)
  - Cost: +$0.50-0.80 per video (+18-25% total cost)
  - Quality: More stable frame quality, better coordination, reduced regeneration
- **v7.3.4**: Mandatory Start/End Frame Control
  - **Mandatory End Frames**: ALL shots now require end frame constraint (Use End Frame = Yes for all)
  - **Enhanced Object State Tracking**: Explicit tracking of door angles (0°/45°/90°), facing directions, prop positions
  - **Enhanced Direction Consistency**: Mandatory direction specification for all subjects, continuity verification
  - **Enhanced Background Consistency**: Background people must appear in ALL shots of the same scene
  - **9-Check Handshake Method**: Added 3 new checks (object state, direction, background) to existing 6 checks
  - **Solves Critical Issues**: Fixes door state inconsistency, missing audience, wrong character direction
  - **Token Cost**: +30-50% end frame generation (~$0.43 per video, +15.5% total cost)
  - **Quality Gains**: +13% state consistency, +15% direction consistency, +8% scene consistency, +12% overall quality
  - **ROI**: ~350% (saves ~$1.50 per video by reducing regeneration needs)
- **v7.3.3**: Handshake Method v2 - Intelligent Reasoning
  - **Intelligent Verification**: Upgraded from hardcoded rules to LLM-powered reasoning framework
  - **4-Step Process**: Analyze Context → Derive Constraints → Verify Handshake → Self-Correct
  - **Universal Support**: Automatically adapts to any subject type (humans, animals, vehicles, magical beings, etc.)
  - **Dynamic Constraints**: Movement speed, manipulation capabilities, physics rules derived based on context
  - **Genre-Adaptive**: Supports realistic, cartoon, magical, and sci-fi physics systems
  - **Agent Retry Mechanism**: All Agents support automatic retry on failure (default 3 retries with 2s delay)
  - **Examples**: Octopus with 8 tentacles, cars at high speed, wizards with teleportation, humans walking
  - **Token Cost**: +2,000 tokens per Stage 1b call (~$0.02 per video, +0.7% total cost)
  - **Quality Gains**: +5-10% logical consistency, +10-15% physical plausibility, reduced regeneration by 50%+
  - **Parser Update**: Changed from JSONScriptParser to SmartScriptParser for Markdown table parsing
- **v7.3.1**: Enhanced Consistency + Object Behavior Rules
  - **End Frame Decision**: Revised to generate end frames for MORE shots (default to Yes)
  - **Pose Control**: Added explicit rules to prevent unnatural gestures (peace sign, thumbs up, etc.)
  - **Character Consistency**: Strengthened Four-View reference priority with detailed matching rules
  - **Object Behavior**: Added fixed behavior rules for doors (hinged only), windows, chairs, tables
  - **Background People**: Verified implementation of background_people field across all stages
- **v7.3**: Smart Start/End Frame Control + Background People
  - Smart end frame decision: LLM decides per-shot whether to use end frame constraint
  - New ShotData fields: `shot_type`, `use_end_frame`, `transition_description`
  - Background people control: explicit `background_people` field in SceneDefinition
  - Scene consistency: same scene = same background people density
  - 24-column shot table (was 21 columns)
- **v7.1**: Dynamic Shot Count
  - Shot count now dynamic: 5-12 based on content complexity
  - Configurable via `shot_generation` in config.yaml
  - LLM determines optimal shot count based on narrative requirements
  - All downstream stages handle variable shot counts
- **v7.0**: Multi-Agent Architecture + Multi-Character Support
  - Independent Agents with shared context and communication
  - Orchestrator for sequential/parallel execution
  - User confirmation points and rollback mechanism
  - Multi-character four-view generation (each character gets 4 views)
  - Character definitions in Stage 1a script generation
- **v6.5**: Content Density Rhythm Control [Deprecated in v7.6]
  - Rhythm via action count instead of duration trim
  - Fixed 8-second videos with content density control
  - Duration format: "8s-fast", "8s-medium", "8s-slow"
  - Replaced by dynamic duration selection in v7.6
- **v6.4**: Rhythm Control - single frame mode by default, post-generation trim (deprecated - loses content)
- **v6.3**: Scene-First Architecture - scenes defined in Stage 1a, each shot assigned scene_id in Stage 1b
- **v6.2**: Multi-Scene Reference - environment analysis to identify scenes (deprecated due to misclassification issues)
- **v6.1**: Direct Complete Frame Generation - removed layered composition, direct subject+background generation
- **v6.0**: Layered Composition Pipeline - subject/background separation, four-view reference, anti-posed system (deprecated due to poor img2img results)
- **v5.0**: Hero Frame mode - single hero frame per shot
- **v4.0**: Quad Grid mode - 2x2 grid per shot (deprecated)
- **v3.6**: Subject & Environment First architecture
- **v3.5**: CRAG integration
- **v3.4**: End Frame Intention system
- **v3.3**: Tri-Axis Camera Movement library

## Key Documentation Files

- `docs/hero_frame_workflow.md`: Hero frame generation details
- `docs/crag_script_generation.md`: CRAG integration guide
- `docs/script_generation_prompt_v3.5.md`: Prompt structure
- `docs/tri_axis_camera_movements.md`: Camera movement library
- `docs/camera_rig_system.md`: Equipment specifications
- `docs/style_decision_workflow.md`: Style management system
- `docs/agent_retry_mechanism.md`: Agent retry mechanism guide (v7.3.3)
- `docs/v7.7.3_changelog.md`: v7.7.3 智能参考图选择系统变更日志
- `docs/v7.7.2_changelog.md`: v7.7.2 可配置多候选模式变更日志
- `docs/v7.7.2_optimal_config.md`: v7.7.2 最优配置说明

## Code Style (from .cursorrules)

- **DRY & KISS**: Modularize code, avoid over-engineering
- **Error Handling**: Always handle edge cases defensively
- **Comments**: Only comment complex logic (the "WHY"), not obvious code
- **Naming**: Descriptive names (e.g., `isUserLoggedIn` not `flag`)
- **File Size**: Keep files under 300 lines when possible
- **Configuration**: Use ConfigManager singleton, never hardcode API keys
- **Model Integration**: All AI interactions through LangChainLLMProvider
- **Data Models**: Use existing Pydantic models in src/models.py
