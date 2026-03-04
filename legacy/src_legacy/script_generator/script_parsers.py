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
        # v7.15: 支持多种格式：
        # 1. SCENE_X: scene_id | location_type | description
        # 2. SCENE_X: scene_id | location_type
        # 3. SCENE_X: scene_id
        # v7.15.1: 修复正则 - 支持多行场景定义
        # SCENE_X: scene_id | location_type | description (单行)
        # SCENE_X: scene_id (只有ID，多行描述在后面)
        scene_pattern = r'SCENE_([A-Z0-9]+):\s*(.+?)(?:\s*\|\s*(.+?)(?:\s*\|\s*(.+?))?)?(?=\nSCENE_|$)'
        scene_matches = list(re.finditer(scene_pattern, scene_block, re.DOTALL | re.IGNORECASE))

        for scene_match in scene_matches:
            scene_id = scene_match.group(2).strip()
            location_type = scene_match.group(3).strip().lower() if scene_match.group(3) else "unknown"
            rest_content = scene_match.group(4).strip() if scene_match.group(4) else ""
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
                        # v7.8.9: 用括号计数判断 JSON 数组是否完整
                        # 避免值中包含 ']' 时提前截断
                        bracket_depth = line_stripped.count('[') - line_stripped.count(']')
                        if bracket_depth <= 0:
                            # 单行 JSON 数组，直接解析
                            background_elements = parse_background_elements_json(
                                '\n'.join(json_buffer)
                            )
                            in_json = False
                            json_buffer = []
                    elif in_json:
                        json_buffer.append(line_stripped)
                        bracket_depth += line_stripped.count('[') - line_stripped.count(']')
                        if bracket_depth <= 0:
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


def _try_fix_json(json_text: str) -> str:
    """
    尝试修复常见的 LLM JSON 格式问题（v7.8.8）

    常见问题：
    - 尾逗号: [{"a":1},]
    - 单引号: [{'a':1}]
    - 未转义换行符
    - ] 后面有多余内容
    """
    text = json_text.strip()
    # 截取到最后一个 ] 为止（去掉 ] 后面的垃圾内容）
    last_bracket = text.rfind(']')
    if last_bracket >= 0:
        text = text[:last_bracket + 1]
    # 移除尾逗号: ,] → ]  ,} → }
    text = re.sub(r',\s*]', ']', text)
    text = re.sub(r',\s*}', '}', text)
    # 单引号 → 双引号（简单替换，不处理嵌套引号）
    text = text.replace("'", '"')
    return text


def parse_background_elements_json(json_text: str) -> List[BackgroundElement]:
    """
    解析背景元素 JSON 数组（v7.8.8: 增强鲁棒性）

    支持两种格式：
    1. 结构化对象数组: [{"element_id":"x","description":"y","importance":"critical",...}]
    2. 简单字符串数组: ["audience in seats","dim aisle lights",...]
       → 自动转换为结构化对象，importance 默认 high

    v7.8.8: 增加 JSON 修复策略（尾逗号、单引号、截断等）
    """
    elements = []

    # 策略1: 直接解析
    elements_data = None
    try:
        elements_data = json.loads(json_text)
    except (json.JSONDecodeError, ValueError):
        pass

    # 策略2: 修复常见格式问题后重试
    if elements_data is None:
        try:
            fixed = _try_fix_json(json_text)
            elements_data = json.loads(fixed)
            print(f"    ⚠️ 背景元素 JSON 经修复后解析成功")
        except (json.JSONDecodeError, ValueError):
            pass

    # 策略3: 用正则提取 JSON 数组
    if elements_data is None:
        array_match = re.search(r'\[.*\]', json_text, re.DOTALL)
        if array_match:
            try:
                fixed = _try_fix_json(array_match.group(0))
                elements_data = json.loads(fixed)
                print(f"    ⚠️ 背景元素 JSON 经正则提取后解析成功")
            except (json.JSONDecodeError, ValueError):
                pass

    if elements_data is None:
        print(f"    ❌ 背景元素 JSON 解析失败（3种策略均失败）: {json_text[:200]}")
        return elements

    try:
        for elem_data in elements_data:
            # v7.8.2: 兼容简单字符串格式
            if isinstance(elem_data, str):
                elem_data = {
                    "element_id": elem_data.lower().replace(" ", "_")[:30],
                    "category": "environment",
                    "description": elem_data,
                    "importance": "high",
                }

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
    except (ValueError, KeyError, TypeError, AttributeError) as e:
        print(f"    ❌ 背景元素构建失败: {e}")
    return elements


def parse_character_definitions(script_content: str) -> List[CharacterDefinition]:
    """
    从 LLM 输出中解析角色定义（v7.10: 支持 is_group 标记）

    支持格式：
    ===CHARACTER_DEFINITIONS===
    CHAR_A: Name | Role | Gender | Age | Appearance | Clothing | Features | Group(yes/no)
    ===END_CHARACTERS===

    第 8 个字段 Group 为可选，缺省时通过 role 字段自动推断。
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
                    rest = char_match.group(8).strip()

                    # v7.10: 尝试拆分第 8 个字段 Features | Group(yes/no)
                    is_group = False
                    parts = rest.split('|')
                    if len(parts) >= 2:
                        features_str = parts[0].strip()
                        group_str = parts[1].strip().lower()
                        is_group = group_str in ('yes', 'true', 'group', '1')
                    else:
                        features_str = rest

                    # 自动推断：role 为 group/crowd/ensemble/extras → is_group
                    if not is_group and role in ('group', 'crowd', 'ensemble', 'extras'):
                        is_group = True

                    distinctive_features = [f.strip() for f in features_str.split(',') if f.strip()]

                    character_definitions.append(CharacterDefinition(
                        character_id=char_id,
                        name=name,
                        role=role if role in ['main', 'supporting', 'background', 'group'] else 'main',
                        gender=gender,
                        age=age,
                        appearance=appearance,
                        clothing=clothing,
                        distinctive_features=distinctive_features,
                        is_group=is_group
                    ))
                    group_tag = " [GROUP]" if is_group else ""
                    print(f"    ✓ 角色: {name} ({role}, {gender}, {age}){group_tag}")
                except Exception as e:
                    print(f"    ❌ 角色解析失败: {line[:50]}... - {e}")

    if character_definitions:
        print(f"  ✅ 成功解析 {len(character_definitions)} 个角色定义")
    else:
        print("  ⚠️ 未能解析角色定义")

    return character_definitions
