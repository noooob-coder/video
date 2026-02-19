"""
剧本定义解析工具（v7.8 共享模块）

从 LLM 输出中解析场景定义、角色定义、背景元素。
供 FullScriptGenerator 和 DirectStoryboardGenerator 共用，消除代码重复。
"""
import json
import re
from typing import List

from ..models import (
    SceneDefinition, CharacterDefinition, BackgroundElement,
    ElementImportance, ConsistencyLevel, ElementState
)


def parse_scene_definitions(script_content: str) -> List[SceneDefinition]:
    """
    从 LLM 输出中解析场景定义（v7.7.3 时间段增强）

    支持格式：
    ===SCENE_DEFINITIONS===
    SCENE_A: [scene_id] | [location_type] | [description]
    SCENE_IDENTITY: ...
    NARRATIVE_ROLE: ...
    BACKGROUND_ELEMENTS: [JSON]
    ===END_SCENES===
    """
    scene_definitions = []

    # 提取场景定义块
    scene_block_pattern = r'===SCENE_DEFINITIONS===(.*?)===END_SCENES==='
    match = re.search(scene_block_pattern, script_content, re.DOTALL | re.IGNORECASE)

    if not match:
        alt_pattern = r'SCENE_DEFINITIONS(.*?)END_SCENES'
        alt_match = re.search(alt_pattern, script_content, re.DOTALL | re.IGNORECASE)
        if alt_match:
            match = alt_match

    if match:
        scene_block = match.group(1).strip()
        scene_pattern = r'SCENE_([A-Z]+):\s*(.+?)\s*\|\s*(.+?)\s*\|\s*(.+?)(?=\nSCENE_|$)'
        scene_matches = list(re.finditer(scene_pattern, scene_block, re.DOTALL | re.IGNORECASE))

        for scene_match in scene_matches:
            scene_id = scene_match.group(2).strip()
            location_type = scene_match.group(3).strip().lower()
            rest_content = scene_match.group(4).strip()
            scene_name = scene_id

            description_lines = []
            scene_identity = ""
            narrative_role = ""
            background_elements = []

            lines = rest_content.split('\n')
            current_section = "description"
            json_buffer = []
            in_json = False

            for line in lines:
                line_stripped = line.strip()

                if line_stripped.startswith('SCENE_IDENTITY:'):
                    current_section = "identity"
                    scene_identity = line_stripped.replace('SCENE_IDENTITY:', '').strip()
                elif line_stripped.startswith('NARRATIVE_ROLE:'):
                    current_section = "role"
                    narrative_role = line_stripped.replace('NARRATIVE_ROLE:', '').strip()
                elif line_stripped.startswith('BACKGROUND_ELEMENTS:'):
                    current_section = "elements"
                    in_json = False
                elif current_section == "elements":
                    if line_stripped.startswith('['):
                        in_json = True
                        json_buffer = [line_stripped]
                    elif in_json:
                        json_buffer.append(line_stripped)
                        if line_stripped.endswith(']'):
                            background_elements = parse_background_elements_json(
                                '\n'.join(json_buffer)
                            )
                            in_json = False
                            json_buffer = []
                elif current_section == "description":
                    if line_stripped and not line_stripped.startswith('SCENE_'):
                        description_lines.append(line_stripped)

            description = ' '.join(description_lines) if description_lines else rest_content.split('\n')[0]

            if scene_identity:
                scene_name = scene_identity
            else:
                scene_name = scene_id.replace('_', ' ').title()

            scene_definitions.append(SceneDefinition(
                scene_id=scene_id,
                scene_name=scene_name,
                location_type=location_type,
                description=description,
                scene_identity=scene_identity,
                narrative_role=narrative_role,
                background_elements=background_elements
            ))
            print(f"    ✅ 场景: {scene_id} - {scene_name}")

    if not scene_definitions:
        print("  ⚠️ 未能解析场景定义，创建默认场景")
        scene_definitions.append(SceneDefinition(
            scene_id="scene_default",
            scene_name="Default Scene",
            location_type="general",
            description="Default scene for the story",
            scene_identity="General scene",
            narrative_role="Main story location"
        ))

    print(f"  ✅ 场景定义解析完成，共 {len(scene_definitions)} 个场景")
    return scene_definitions


def parse_background_elements_json(json_text: str) -> List[BackgroundElement]:
    """解析背景元素 JSON 数组"""
    elements = []
    try:
        elements_data = json.loads(json_text)
        for elem_data in elements_data:
            try:
                importance = ElementImportance(str(elem_data.get('importance', 'medium')).lower())
            except ValueError:
                importance = ElementImportance.MEDIUM
            try:
                consistency = ConsistencyLevel(str(elem_data.get('consistency', 'should-match')).lower())
            except ValueError:
                consistency = ConsistencyLevel.SHOULD_MATCH
            try:
                state_type = ElementState(str(elem_data.get('state_type', 'static')).lower())
            except ValueError:
                state_type = ElementState.STATIC

            state_changes = None
            raw_sc = elem_data.get('state_changes')
            if isinstance(raw_sc, dict) and all(isinstance(v, str) for v in raw_sc.values()):
                state_changes = raw_sc

            elements.append(BackgroundElement(
                element_id=elem_data.get('element_id', ''),
                category=elem_data.get('category', ''),
                description=elem_data.get('description', ''),
                importance=importance,
                consistency=consistency,
                state_type=state_type,
                state_changes=state_changes,
                spatial_info=elem_data.get('spatial_info'),
                reasoning=elem_data.get('reasoning', '')
            ))
        if elements:
            critical = [e for e in elements if e.importance == ElementImportance.CRITICAL]
            print(f"    ✓ 解析 {len(elements)} 个背景元素（{len(critical)} 个 CRITICAL）")
    except (json.JSONDecodeError, ValueError, KeyError, TypeError) as e:
        print(f"    ❌ 背景元素 JSON 解析失败: {e}")
    return elements


def parse_character_definitions(script_content: str) -> List[CharacterDefinition]:
    """
    从 LLM 输出中解析角色定义

    支持格式：
    ===CHARACTER_DEFINITIONS===
    CHAR_A: Name | Role | Gender | Age | Appearance | Clothing | Features
    ===END_CHARACTERS===
    """
    character_definitions = []

    char_block_pattern = r'===CHARACTER_DEFINITIONS===(.*?)===END_CHARACTERS==='
    match = re.search(char_block_pattern, script_content, re.DOTALL | re.IGNORECASE)

    if not match:
        alt_pattern = r'CHARACTER_DEFINITIONS(.*?)END_CHARACTERS'
        alt_match = re.search(alt_pattern, script_content, re.DOTALL | re.IGNORECASE)
        if alt_match:
            match = alt_match

    if match:
        char_block = match.group(1).strip()
        lines = char_block.split('\n')

        for line in lines:
            line = line.strip()
            if not line or line.startswith('#'):
                continue

            char_pattern = r'CHAR_([A-Z]+):\s*(.+?)\s*\|\s*(.+?)\s*\|\s*(.+?)\s*\|\s*(.+?)\s*\|\s*(.+?)\s*\|\s*(.+?)\s*\|\s*(.+)'
            char_match = re.match(char_pattern, line, re.IGNORECASE)

            if char_match:
                try:
                    char_id = f"char_{char_match.group(1).lower()}"
                    name = char_match.group(2).strip()
                    role = char_match.group(3).strip().lower()
                    gender = char_match.group(4).strip()
                    age = char_match.group(5).strip()
                    appearance = char_match.group(6).strip()
                    clothing = char_match.group(7).strip()
                    features_str = char_match.group(8).strip()

                    distinctive_features = [f.strip() for f in features_str.split(',') if f.strip()]

                    character_definitions.append(CharacterDefinition(
                        character_id=char_id,
                        name=name,
                        role=role if role in ['main', 'supporting', 'background'] else 'main',
                        gender=gender,
                        age=age,
                        appearance=appearance,
                        clothing=clothing,
                        distinctive_features=distinctive_features
                    ))
                    print(f"    ✓ 角色: {name} ({role}, {gender}, {age})")
                except Exception as e:
                    print(f"    ❌ 角色解析失败: {line[:50]}... - {e}")

    if character_definitions:
        print(f"  ✅ 成功解析 {len(character_definitions)} 个角色定义")
    else:
        print("  ⚠️ 未能解析角色定义")

    return character_definitions
