# Repository Guidelines

## Language & Communication
- Default all assistant-user communication to Simplified Chinese in this repository.
- Keep code, commands, file paths, API names, and error messages in their original form (usually English).
- Do not switch to English unless the user explicitly requests it.

## Project Structure & Module Organization
- `src/` contains the main application code. Core areas include `agents/` (pipeline orchestration), `hero_frame_pipeline/` (end-to-end flow), `script_generator/`, `rag/`, `core/`, and `utils/`.
- `config/` stores runtime YAML files such as `config.yaml`, `prompts.yaml`, and camera/physics constraints.
- `data/knowledge_base/` contains Markdown knowledge sources used by CRAG/RAG retrieval.
- `scripts/` holds maintenance utilities (for example `build_knowledge_base.py`).
- `docs/` contains workflow and version documentation.
- `outputs/` is for generated artifacts (frames/videos) and should stay local.
- Tests are script-based: root smoke tests (for example `test_simple_workflow.py`) plus local integration scripts in `test_code/` (gitignored).

## Build, Test, and Development Commands
```bash
conda create -n video_generate python=3.10
conda activate video_generate
pip install -r requirements.txt
Copy-Item .env.example .env

python main.py
python main.py "城市夜雨中的追逐戏" -r "强调手持镜头感" --auto-approve
python simple_workflow_main.py "一个钢琴家在音乐厅演奏"
python scripts/build_knowledge_base.py --type all
python -m compileall src
python test_simple_workflow.py
```
- Use `python test_code/test_four_view.py` for local four-view API verification when needed.

## Coding Style & Naming Conventions
- Use 4-space indentation.
- Naming: classes in `PascalCase`; functions/variables in `snake_case`; constants in `UPPER_SNAKE_CASE`.
- Keep new modules aligned to pipeline stages (example: `src/<feature>_generator/`).
- Prefer explicit type hints and structured `logging` for new public functions and entry points.

## Testing Guidelines
- Test file names should follow `test_*.py`.
- Put disposable integration tests in `test_code/` (do not commit).
- Many tests call external APIs; document required `.env` keys in test headers or PR notes.
- Before opening a PR, run `python -m compileall src` and at least one relevant workflow test.

## Commit & Pull Request Guidelines
- Follow the README commit format: `添加/实现/重构/修复/更新/简化：<summary>`.
- Existing history includes very short messages (for example `a`, `aa`); avoid this in new commits.
- Keep each commit scoped to one logical change.
- PRs should include purpose, changed modules, commands run, config/env impact, and sample output paths or screenshots for media changes.

## Security & Configuration Tips
- Keep secrets in `.env` only; never commit `.env`.
- Do not commit generated outputs or local `test_code/` artifacts.
- When adding provider integrations, update both `.env.example` and `README.md` with required keys.
