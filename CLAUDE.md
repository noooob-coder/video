# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is an AI-powered video generation system that transforms text themes into professional-quality short videos through a 7-stage pipeline. The system uses multiple AI models (GPT-5.2, Gemini 3 Pro Image Preview 2K, Veo 3.1 Pro) to generate scripts, mood boards, character references, hero frames, and final videos.

**Current Version**: v5.0 (Hero Frame Pipeline with CRAG enhancement)

## Core Architecture

### Pipeline Flow (7 Stages)

```
Stage 0: Style Decision (Photorealistic vs Anime)
    ↓
Stage 1a: Full Script Generation (CRAG-enhanced, 200-300 words)
    ↓
Stage 1b: Beat Breakdown (9 shots with 14-column Markdown table)
    ↓
Stage 2: Camera Rig Selection (professional equipment specs)
    ↓
Stage 3: Mood Board Generation (visual style guide + reference image, Gemini 3 Pro Image Preview 2K)
    ↓
Stage 4: Subject Analysis + Character Views (three-view reference, optional, Gemini 3 Pro Image Preview 2K)
    ↓
Stage 5: Hero Frame Generation (9 individual high-res frames, 1920x1080+, Gemini 3 Pro Image Preview 2K)
    ↓
Stage 6: Video Generation (9 individual videos from start+end frames, Veo 3.1 Pro)
    ↓
Stage 7: Video Merging (moviepy → final MP4)
```

### Key Architectural Patterns

1. **Interface Segregation**: All generators implement interfaces from `src/interfaces/` (e.g., `IGenerator`, `ILLMProvider`)

2. **Pipeline Pattern**: `HeroFramePipeline` orchestrates all stages with clear data flow between components

3. **Strategy Pattern**: Multiple generation strategies supported (Hero Frame vs Quad Grid modes)

4. **CRAG Integration**: Corrective Retrieval-Augmented Generation enhances script quality through knowledge retrieval from `data/knowledge_base/`

5. **Two-Phase Script Generation**:
   - Phase 1a: Generate full narrative script (prose format)
   - Phase 1b: Break down into exactly 9 shots with structured metadata

### Critical Data Models (src/models.py)

- **FullScript**: Complete narrative script (Stage 1a output)
- **Script**: 9-shot structured script with `List[ShotData]` (Stage 1b output)
- **ShotData**: 14 fields per shot including Subject, Environment, Duration, Optical Rig, Tri-Axis Movement, Narrative Intent, Visual Description, Start Frame Intention, End Frame Intention, Reference Anchor, Sound Design, Director's Note
- **MoodBoard**: Color palette, style keywords, reference images
- **CharacterView**: Three-view reference with style analysis (photorealistic vs anime detection)
- **CameraRigConfig**: Professional equipment specifications
- **FinalVideo**: Complete output with all metadata

### Module Responsibilities

**Script Generation** (`src/script_generator/`):
- `FullScriptGenerator`: CRAG-enhanced narrative generation (GPT-5.2)
- `BeatBreakdownGenerator`: Breaks full script into 9 shots with 14-column table
- `ScriptRetriever`: RAG retrieval from knowledge base

**Style Management** (`src/core/style_manager.py`):
- Centralized style decision (Photorealistic vs Anime)
- Keyword-based detection from user input
- Style enforcement text generation for all downstream stages

**Subject Analysis** (`src/core/subject_analyzer.py`):
- Detects main subjects in script (character, creature, object, location, vehicle, abstract)
- Determines if visual consistency is needed
- Generates detailed subject descriptions

**Generation Modules**:
- `MoodBoardGenerator`: Visual style guide + reference image (Gemini 3 Pro Image Preview 2K)
- `CharacterViewGenerator`: Three-view reference for subjects (Gemini 3 Pro Image Preview 2K, National Geographic quality)
- `HeroFrameGenerator`: Generates start frame + end frame per shot (Gemini 3 Pro Image Preview 2K, 1920x1080+, 18 total frames for 9 shots)
- `NewVideoGenerator`: Image-to-video generation from start+end frames (Veo 3.1 Pro)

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
# Interactive CLI
python main.py

# Test hero frame workflow
python test_code/test_hero_frame_workflow.py
```

### Syntax Check
```bash
python -m compileall src
```

## Configuration Management

### API Configuration (config/config.yaml)
- **Multi-source support**: OpenAI, Google, DeepSeek, Local
- **Module-specific models**: Each module can use different models
- **Text generation**: GPT-5.2 for all text tasks
- **Image generation**: Gemini 3 Pro Image Preview 2K (2K resolution, HD quality)
- **Video generation**: Veo 3.1 Pro (16:9 aspect ratio, up to 60 minutes timeout)

### Environment Variables (.env)
```
OPENAI_API_KEY=your_key
GOOGLE_API_KEY=your_key
DEEPSEEK_API_KEY=your_key
```

### Prompt Management (config/prompts.yaml)
- All AI prompts stored in YAML
- Accessed via `PromptManager` singleton
- 11,706 lines of comprehensive prompt templates

## Critical Implementation Rules

### 1. Data Flow Integrity
- **Stage 1b → Stage 5**: Use all 14 ShotData fields
- **Stage 5 → Stage 6**: Pass start frames + end frames (2 images per shot) + Script object
- **Start Frame Generation**: Uses 7 fields (Subject, Environment, Subject-Environment Relationship, Optical Rig, Visual Description, Start Frame Intention, Visual Style)
- **End Frame Generation**: Uses 7 fields (Subject, Environment, Subject-Environment Relationship, Optical Rig, Visual Description, End Frame Intention, Visual Style)
- **Video Generation**: Uses 7 fields (Start Frame image, End Frame image, Narrative Intent, Tri-Axis Movement, Optical Rig, Duration, Director's Note)

### 2. Style Consistency
- **StyleManager** is the single source of truth for style decisions
- All generators must respect style enforcement text
- Character reference overrides all other style instructions if present

### 3. Subject & Environment First (v3.6 Architecture)
- Every shot must define Subject and Environment before other parameters
- All downstream parameters (camera movement, narrative intent) build on this foundation
- Subject: Type, state, position, appearance
- Environment: Location type, name, mood, details, evolution

### 4. CRAG Integration
- Script generation uses knowledge retrieval from `data/knowledge_base/`
- Query rewriting for better retrieval
- Quality evaluation of retrieved documents
- Optional web search fallback

### 5. Error Handling
- Retry mechanisms with exponential backoff
- Graceful degradation (CRAG → basic generation)
- Automatic fallbacks (moviepy → ffmpeg)
- Content filtering for sensitive words

### 6. File Organization
```
outputs/
├── scripts/          # Generated scripts
├── mood_boards/      # Mood board images
├── character_views/  # Three-view references
├── keyframes/
│   └── hero_frames/  # Hero frame images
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
- ShotData has 14 fields - changing this affects multiple modules
- Update `ChineseScriptParser` if table structure changes
- Update `HeroFrameGenerator` and `NewVideoGenerator` if field usage changes
- Document which fields are used in which stages
- **Start Frame Intention**: Used only in Stage 5 for generating start frames (static state)
- **End Frame Intention**: Used only in Stage 5 for generating end frames (static state)
- **Narrative Intent**: Used only in Stage 6 for video generation (dynamic motion between frames)

## Important Constraints

### Video Generation Limitations
- **Duration**: Configurable per shot (Veo 3.1 Pro supports longer durations)
- **Resolution**: High-definition output
- **Total shots**: Exactly 9 (enforced throughout pipeline)
- **Aspect ratio**: 16:9 or 9:16 (configurable in config.yaml)

### Style Requirements
- **Default**: Photorealistic, cinema-quality
- **Alternative**: Anime/manga (only if character reference is anime style)
- **Forbidden**: Mixed styles within same video
- **Detection**: Automatic via StyleManager keyword analysis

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
1. **Script parsing fails**: Check Markdown table format in Stage 1b output
2. **Style inconsistency**: Verify StyleManager is used in all generators
3. **Video generation timeout**: Check retry configuration in config.yaml
4. **Missing character views**: Verify subject analysis detected a main subject

### Logging
- Use Python's `logging` module
- Logger instances: `logger = logging.getLogger(__name__)`
- Log levels: INFO for stage completion, WARNING for fallbacks, ERROR for failures

## Version History Context

- **v5.0** (Current): Hero Frame mode - single hero frame per shot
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

## Code Style (from .cursorrules)

- **DRY & KISS**: Modularize code, avoid over-engineering
- **Error Handling**: Always handle edge cases defensively
- **Comments**: Only comment complex logic (the "WHY"), not obvious code
- **Naming**: Descriptive names (e.g., `isUserLoggedIn` not `flag`)
- **File Size**: Keep files under 300 lines when possible
- **Configuration**: Use ConfigManager singleton, never hardcode API keys
- **Model Integration**: All AI interactions through LangChainLLMProvider
- **Data Models**: Use existing Pydantic models in src/models.py
