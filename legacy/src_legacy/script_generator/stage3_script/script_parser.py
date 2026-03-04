"""
剧本解析器实现 - v7.5.2.2 多角色参考优化 + v7.3 智能首尾帧支持

负责将LLM生成的原始文本解析为结构化的场景列表
支持多种格式：
- 场景1：xxx / 场景1:xxx
- Scene 1: xxx
- 1. xxx / 1) xxx
- 【场景一】xxx
- 第一场：xxx
- 段落分割（fallback）

v7.5.2.2 新增：支持 25 列表格（增加 Characters in Shot 列）
v7.3 新增：支持 24 列表格（增加 Shot Type、Use End Frame、Transition Description 列）
v7.1 新增：动态分镜数量支持（从配置读取最小分镜数）
v6.3 新增：支持 21 列表格（增加 Scene ID 列）
"""
from typing import List, Optional
import re

from ...interfaces import IScriptParser
from ...core import ConfigManager


class SmartScriptParser(IScriptParser):
    """
    智能剧本解析器
    
    自动检测并解析多种场景格式
    """
    
    # 各种场景格式的正则表达式
    PATTERNS = [
        # 场景1：xxx 或 场景1:xxx 或 场景 1：xxx
        re.compile(r'^场景\s*(\d+)\s*[：:]\s*(.+)', re.MULTILINE),
        # 【场景一】xxx 或 【场景1】xxx
        re.compile(r'^【场景[一二三四五六七八九十\d]+】\s*(.+)', re.MULTILINE),
        # 第一场：xxx 或 第1场：xxx
        re.compile(r'^第[一二三四五六七八九十\d]+场[：:]\s*(.+)', re.MULTILINE),
        # Scene 1: xxx
        re.compile(r'^Scene\s*\d+\s*[：:]\s*(.+)', re.MULTILINE | re.IGNORECASE),
        # 1. xxx 或 1) xxx 或 1、xxx
        re.compile(r'^(\d+)\s*[\.）\)、]\s*(.+)', re.MULTILINE),
    ]
    
    # 段落分隔符
    PARAGRAPH_SEPARATORS = ['\n\n', '\r\n\r\n']
    
    def parse(self, content: str) -> List[str]:
        """
        解析剧本内容，提取场景列表
        
        自动检测格式并使用最合适的解析方式
        
        Args:
            content: 原始剧本文本
            
        Returns:
            场景描述列表
        """
        if not content or not content.strip():
            return []
        
        content = content.strip()
        
        # 尝试各种模式
        for pattern in self.PATTERNS:
            scenes = self._parse_with_pattern(content, pattern)
            if scenes and len(scenes) >= 2:  # 至少2个场景才认为解析成功
                return scenes
        
        # 尝试按段落分割
        scenes = self._parse_by_paragraphs(content)
        if scenes and len(scenes) >= 2:
            return scenes
        
        # 尝试按行分割（每行一个场景）
        scenes = self._parse_by_lines(content)
        if scenes and len(scenes) >= 2:
            return scenes
        
        # 最后的fallback：整个内容作为一个场景
        return [content] if content else []
    
    def _parse_with_pattern(self, content: str, pattern: re.Pattern) -> List[str]:
        """使用正则表达式模式解析"""
        scenes = []
        matches = pattern.findall(content)
        
        for match in matches:
            # match 可能是 tuple（有分组）或 string
            if isinstance(match, tuple):
                # 取最后一个非空分组作为场景描述
                scene_desc = match[-1] if match[-1] else match[0]
            else:
                scene_desc = match
            
            scene_desc = scene_desc.strip()
            if scene_desc and len(scene_desc) > 5:  # 场景描述至少5个字符
                scenes.append(scene_desc)
        
        return scenes
    
    def _parse_by_paragraphs(self, content: str) -> List[str]:
        """按段落分割解析"""
        # 标准化换行符
        content = content.replace('\r\n', '\n')
        
        # 按双换行分割
        paragraphs = re.split(r'\n\s*\n', content)
        
        scenes = []
        for para in paragraphs:
            para = para.strip()
            # 过滤掉太短的段落和标题行
            if para and len(para) > 20 and not self._is_title_line(para):
                # 清理段落开头的编号
                cleaned = self._clean_scene_prefix(para)
                if cleaned:
                    scenes.append(cleaned)
        
        return scenes
    
    def _parse_by_lines(self, content: str) -> List[str]:
        """按行分割解析（适用于每行一个场景的格式）"""
        lines = content.strip().split('\n')
        scenes = []
        
        for line in lines:
            line = line.strip()
            # 过滤掉太短的行和标题行
            if line and len(line) > 15 and not self._is_title_line(line):
                cleaned = self._clean_scene_prefix(line)
                if cleaned:
                    scenes.append(cleaned)
        
        return scenes
    
    def _is_title_line(self, text: str) -> bool:
        """判断是否是标题行"""
        title_patterns = [
            r'^#',  # Markdown标题
            r'^剧本[：:]',
            r'^标题[：:]',
            r'^主题[：:]',
            r'^故事[：:]',
            r'^简介[：:]',
            r'^概述[：:]',
        ]
        for pattern in title_patterns:
            if re.match(pattern, text):
                return True
        return False
    
    def parse_storyboard_script(self, content: str) -> List[str]:
        """
        解析分镜脚本，提取所有镜头描述
        支持动态分镜数量（v7.1）

        Args:
            content: 分镜脚本内容（包含markdown表格）

        Returns:
            镜头描述列表（按顺序排列）

        Raises:
            ValueError: 如果无法解析出足够的镜头
        """
        if not content or not content.strip():
            raise ValueError("剧本内容为空")

        # 从配置获取最小分镜数量
        config_manager = ConfigManager()
        shot_config = config_manager.get("shot_generation", {})
        min_shots = shot_config.get("min_shots", 5)

        content = content.strip()
        shots = []

        # 尝试解析markdown表格格式
        shots = self._parse_markdown_tables(content)
        if shots and len(shots) >= min_shots:
            print(f"      ✓ 表格解析成功，提取到{len(shots)}个镜头")
            return shots

        # 如果表格解析失败，尝试按行解析
        shots = self._parse_storyboard_by_lines(content)
        if shots and len(shots) >= min_shots:
            print(f"      ✓ 按行解析成功，提取到{len(shots)}个镜头")
            return shots

        # 解析失败，抛出错误
        error_msg = f"❌ 分镜脚本解析失败！只提取到{len(shots)}个镜头，需要至少{min_shots}个镜头。"
        error_msg += "\n请检查剧本生成器是否正确生成了分镜脚本。"
        error_msg += f"\n\n剧本内容预览:\n{content[:500]}..."
        print(error_msg)
        raise ValueError(error_msg)
    
    def _parse_markdown_tables(self, content: str) -> List[str]:
        """解析markdown表格格式的分镜脚本，返回Visual Description列表"""
        shots = []
        
        # 如果内容包含思考过程标记，提取实际内容
        content = self._extract_actual_content(content)
        
        # 调试：打印提取后的内容
        print(f"      [DEBUG] 提取后内容长度: {len(content)} 字符")
        print(f"      [DEBUG] 内容前300字符: {content[:300]}...")
        
        # 查找所有表格行（包含 | 分隔符的行）
        lines = content.split('\n')
        print(f"      [DEBUG] 总行数: {len(lines)}")
        
        # 首先找到表头行，确定各列的位置
        header_line = None
        header_indices = {}
        header_line_num = -1
        
        for idx, line in enumerate(lines):
            line_stripped = line.strip()
            if '|' in line_stripped and (
                'No.' in line_stripped or 'Shot #' in line_stripped or 'Shot' in line_stripped
            ) and ('Subject' in line_stripped or 'Scene' in line_stripped):
                header_line = line_stripped
                header_line_num = idx
                print(f"      [DEBUG] 找到表头 (第{idx}行)")
                # 解析表头，找到各列的索引
                columns = [col.strip() for col in line_stripped.split('|')]
                columns = [col for col in columns if col]
                print(f"      [DEBUG] 表头列数: {len(columns)}")
                print(f"      [DEBUG] 表头: {columns}")

                for col_idx, col in enumerate(columns):
                    col_lower = col.lower()
                    if 'no.' in col_lower or (col_lower.startswith('shot') and '#' in col_lower):
                        header_indices['no'] = col_idx
                    elif 'visual description' in col_lower or ('visual' in col_lower and 'desc' in col_lower):
                        header_indices['visual'] = col_idx
                    elif 'narrative intent' in col_lower or 'narrative' in col_lower:
                        header_indices['narrative'] = col_idx
                    elif ('emotion' in col_lower or 'intent' in col_lower) and 'frame' not in col_lower:
                        header_indices['narrative'] = col_idx
                    elif 'action' in col_lower and 'camera' not in col_lower:
                        header_indices['visual'] = header_indices.get('visual', col_idx)
                    elif 'composition' in col_lower:
                        header_indices['visual'] = header_indices.get('visual', col_idx)

                print(f"      [DEBUG] 列索引: {header_indices}")
                break
        
        # 如果找到了表头，按照表头位置解析数据行
        if header_line and header_line_num >= 0:
            data_row_count = 0
            for idx, line in enumerate(lines):
                # 跳过表头之前的行
                if idx <= header_line_num:
                    continue
                    
                line_stripped = line.strip()
                # 跳过分隔符行和空行
                if not line_stripped or '|' not in line_stripped or line_stripped.startswith('|---'):
                    continue
                
                # 分割表格列
                columns = [col.strip() for col in line_stripped.split('|')]
                columns = [col for col in columns if col]
                
                # 需要至少有足够的列
                if len(columns) >= 3:
                    data_row_count += 1
                    print(f"      [DEBUG] 数据行{data_row_count} (第{idx}行): {len(columns)}列")
                    
                    # 优先使用 Visual Description 列
                    visual_desc = None
                    
                    if 'visual' in header_indices and header_indices['visual'] < len(columns):
                        visual_desc = columns[header_indices['visual']]
                        print(f"      [DEBUG] 使用Visual Description列")
                    elif 'narrative' in header_indices and header_indices['narrative'] < len(columns):
                        visual_desc = columns[header_indices['narrative']]
                        print(f"      [DEBUG] 使用Narrative Intent列")
                    else:
                        # 最后的fallback：找最长的列
                        visual_desc = max(columns, key=len) if columns else None
                        print(f"      [DEBUG] 使用最长列作为描述")
                    
                    if visual_desc and len(visual_desc) > 20:
                        shots.append(visual_desc)
                        print(f"      [DEBUG] ✓ 提取镜头 (长度: {len(visual_desc)})")
                    else:
                        print(f"      [DEBUG] ✗ 描述太短或为空")
            
            print(f"      [DEBUG] 共提取 {len(shots)} 个镜头")
        else:
            print(f"      [DEBUG] 未找到有效表头")
        
        return shots
    
    def parse_structured_shots(self, content: str) -> List:
        """
        解析分镜脚本，提取结构化的镜头数据（v7.1 动态分镜支持）

        Args:
            content: 分镜脚本内容（包含markdown表格）

        Returns:
            ShotData 对象列表

        Raises:
            ValueError: 如果无法解析出足够的镜头
        """
        from ...models import ShotData

        if not content or not content.strip():
            raise ValueError("剧本内容为空")

        # 从配置获取最小分镜数量
        config_manager = ConfigManager()
        shot_config = config_manager.get("shot_generation", {})
        min_shots = shot_config.get("min_shots", 5)

        content = content.strip()
        shots = []

        # 尝试解析markdown表格格式
        shots = self._parse_markdown_tables_structured(content)
        if shots and len(shots) >= min_shots:
            print(f"      ✓ 结构化表格解析成功，提取到{len(shots)}个镜头")
            return shots

        # 解析失败，抛出错误
        error_msg = f"❌ 结构化分镜脚本解析失败！只提取到{len(shots)}个镜头，需要至少{min_shots}个镜头。"
        error_msg += "\n请检查剧本生成器是否正确生成了包含所有列的分镜脚本。"
        error_msg += f"\n\n剧本内容预览:\n{content[:500]}..."
        print(error_msg)
        raise ValueError(error_msg)
    
    def _parse_markdown_tables_structured(self, content: str) -> List:
        """解析markdown表格格式，返回结构化的ShotData对象列表（支持21列或24列）"""
        from ...models import ShotData

        shots = []

        # 如果内容包含思考过程标记，提取实际内容
        content = self._extract_actual_content(content)

        lines = content.split('\n')
        print(f"      [DEBUG] 总行数: {len(lines)}")

        # 首先找到表头行，确定各列的位置
        header_line = None
        header_indices = {}
        header_line_num = -1

        for idx, line in enumerate(lines):
            line_stripped = line.strip()
            # 找到第一个包含表头关键词的行（支持多种变体）
            if '|' in line_stripped and (
                ('No.' in line_stripped or 'Shot #' in line_stripped or 'Shot' in line_stripped)
                and ('Subject' in line_stripped or 'Scene' in line_stripped)
            ):
                # 检查下一行是否是分隔符行
                if idx + 1 < len(lines) and '|---' in lines[idx + 1]:
                    header_line = line_stripped
                    header_line_num = idx
                    print(f"      [DEBUG] 找到有效表头行 (第{idx}行)")

                    # 解析表头，找到各列的索引
                    columns = [col.strip() for col in line_stripped.split('|')]
                    columns = [col for col in columns if col]
                    print(f"      [DEBUG] 表头列数: {len(columns)}")

                    for col_idx, col in enumerate(columns):
                        col_lower = col.lower().strip()
                        # No. / Shot #
                        if col_lower in ('no.', 'no', 'shot #', '#'):
                            header_indices['no'] = col_idx
                        # Scene ID
                        elif 'scene' in col_lower and ('id' in col_lower or col_lower == 'scene id'):
                            header_indices['scene_id'] = col_idx
                        # Subject (排除 relationship/environment/action)
                        elif col_lower == 'subject' or ('subject' in col_lower and 'relationship' not in col_lower and 'environment' not in col_lower and 'action' not in col_lower and 'camera' not in col_lower):
                            header_indices['subject'] = col_idx
                        # Environment
                        elif 'environment' in col_lower and 'relationship' not in col_lower and 'subject' not in col_lower:
                            header_indices['environment'] = col_idx
                        # Subject-Environment Relationship
                        elif 'subject-environment' in col_lower or ('relationship' in col_lower and ('subject' in col_lower or 'environment' in col_lower)):
                            header_indices['relationship'] = col_idx
                        # Duration
                        elif 'duration' in col_lower:
                            header_indices['duration'] = col_idx
                        # Optical Rig / Lens
                        elif 'optical' in col_lower or ('rig' in col_lower and 'tri' not in col_lower) or 'lens' in col_lower:
                            header_indices['optical_rig'] = col_idx
                        # Tri-Axis Movement / Camera Movement
                        elif 'tri-axis' in col_lower or ('movement' in col_lower and ('tri' in col_lower or 'camera' in col_lower)):
                            header_indices['movement'] = col_idx
                        # Narrative Intent / Emotion/Intent
                        elif ('narrative' in col_lower or ('emotion' in col_lower and 'intent' in col_lower) or col_lower == 'emotion/intent') and 'frame' not in col_lower:
                            header_indices['narrative'] = col_idx
                        # Visual Description / Composition
                        elif ('visual' in col_lower and 'description' in col_lower) or col_lower == 'composition':
                            header_indices['visual'] = col_idx
                        # Start Frame Intention
                        elif 'start' in col_lower and 'frame' in col_lower and 'action' not in col_lower:
                            header_indices['start_frame'] = col_idx
                        # End Frame Intention
                        elif 'end' in col_lower and 'frame' in col_lower and 'action' not in col_lower:
                            header_indices['end_frame'] = col_idx
                        # Start Subject Action / Action
                        elif 'start' in col_lower and 'subject' in col_lower and 'action' in col_lower:
                            header_indices['start_subject_action'] = col_idx
                        elif col_lower == 'action' and 'start_subject_action' not in header_indices:
                            header_indices['start_subject_action'] = col_idx
                        # End Subject Action
                        elif 'end' in col_lower and 'subject' in col_lower and 'action' in col_lower:
                            header_indices['end_subject_action'] = col_idx
                        # Reference Anchor
                        elif 'reference' in col_lower and 'anchor' in col_lower:
                            header_indices['reference_anchor'] = col_idx
                        # Sound Design
                        elif 'sound' in col_lower and 'design' in col_lower:
                            header_indices['sound'] = col_idx
                        # Director's Note / Continuity/Notes
                        elif ('director' in col_lower and 'note' in col_lower) or 'continuity' in col_lower or col_lower == 'notes':
                            header_indices['note'] = col_idx
                        # Has Subject
                        elif 'has' in col_lower and 'subject' in col_lower:
                            header_indices['has_subject'] = col_idx
                        # Camera Start Offset
                        elif 'camera' in col_lower and 'start' in col_lower and 'offset' in col_lower:
                            header_indices['camera_offset'] = col_idx
                        # Movement Rhythm
                        elif 'movement' in col_lower and 'rhythm' in col_lower:
                            header_indices['movement_rhythm'] = col_idx
                        # Subject Camera Sync
                        elif 'subject' in col_lower and 'camera' in col_lower and 'sync' in col_lower:
                            header_indices['subject_camera_sync'] = col_idx
                        # v7.12: Shot Size (景别) - 优先匹配，避免被 shot_type 覆盖
                        elif 'shot' in col_lower and 'size' in col_lower:
                            header_indices['shot_size'] = col_idx
                        # v7.3: Shot Type (已废弃，保留兼容性)
                        elif 'shot' in col_lower and 'type' in col_lower:
                            header_indices['shot_type'] = col_idx
                        # Use End Frame
                        elif 'use' in col_lower and 'end' in col_lower and 'frame' in col_lower:
                            header_indices['use_end_frame'] = col_idx
                        # Transition Description
                        elif 'transition' in col_lower and 'description' in col_lower:
                            header_indices['transition_description'] = col_idx
                        # Characters in Shot
                        elif 'characters' in col_lower and 'shot' in col_lower:
                            header_indices['characters_in_shot'] = col_idx
                        # v7.11 新增：分镜细节字段
                        # Shot Size
                        elif 'shot' in col_lower and 'size' in col_lower:
                            header_indices['shot_size'] = col_idx
                        # Camera Angle
                        elif 'camera' in col_lower and 'angle' in col_lower:
                            header_indices['camera_angle'] = col_idx
                        # Facing Direction
                        elif 'facing' in col_lower and 'direction' in col_lower:
                            header_indices['facing_direction'] = col_idx
                        # v7.12: Subject State (原 Expression)
                        elif 'subject' in col_lower and 'state' in col_lower:
                            header_indices['subject_state'] = col_idx
                        # v7.12: Appendage State (原 Hand Position)
                        elif 'appendage' in col_lower and 'state' in col_lower:
                            header_indices['appendage_state'] = col_idx
                        # 兼容旧名称
                        elif 'expression' in col_lower:
                            header_indices['subject_state'] = col_idx
                        elif 'hand' in col_lower and 'position' in col_lower:
                            header_indices['appendage_state'] = col_idx
                        # Lighting Detail
                        elif 'lighting' in col_lower and 'detail' in col_lower:
                            header_indices['lighting_detail'] = col_idx
                        # Atmosphere
                        elif col_lower == 'atmosphere':
                            header_indices['atmosphere'] = col_idx
                        # Background Detail
                        elif 'background' in col_lower and 'detail' in col_lower:
                            header_indices['background_detail'] = col_idx
                        # Prop State
                        elif 'prop' in col_lower and 'state' in col_lower:
                            header_indices['prop_state'] = col_idx
                        # Composition Hint
                        elif 'composition' in col_lower and 'hint' in col_lower:
                            header_indices['composition_hint'] = col_idx
                        # Lighting (映射到 visual 的补充)
                        elif 'lighting' in col_lower and 'visual' not in header_indices:
                            header_indices['visual'] = col_idx

                    print(f"      [DEBUG] 识别的列索引: {header_indices}")
                    break

        # 如果找到了表头，按照表头位置解析数据行
        if header_line and header_indices:
            data_row_count = 0
            for idx, line in enumerate(lines):
                # 跳过表头及之前的行
                if idx <= header_line_num + 1:  # +1 跳过分隔符行
                    continue

                line_stripped = line.strip()
                # 跳过空行和非表格行
                if not line_stripped or '|' not in line_stripped:
                    continue
                # 跳过额外的分隔符行
                if '|---' in line_stripped:
                    continue

                # 分割表格列
                columns = [col.strip() for col in line_stripped.split('|')]
                columns = [col for col in columns if col]

                # 需要至少有足够的列（至少9列）
                if len(columns) >= 9:
                    data_row_count += 1
                    print(f"      [DEBUG] 解析数据行 {data_row_count} (第{idx}行): {len(columns)}列")
                    try:
                        # 安全地获取各列数据
                        shot_number = int(columns[header_indices.get('no', 0)]) if 'no' in header_indices and header_indices['no'] < len(columns) else len(shots) + 1
                        # v6.3 新增：Scene ID
                        scene_id = columns[header_indices.get('scene_id', -1)] if 'scene_id' in header_indices and header_indices['scene_id'] < len(columns) else ""
                        subject = columns[header_indices.get('subject', 1)] if 'subject' in header_indices and header_indices['subject'] < len(columns) else ""
                        environment = columns[header_indices.get('environment', 2)] if 'environment' in header_indices and header_indices['environment'] < len(columns) else ""
                        relationship = columns[header_indices.get('relationship', 3)] if 'relationship' in header_indices and header_indices['relationship'] < len(columns) else ""

                        # 解析 duration（可能包含"seconds"或"s"）
                        duration_str = columns[header_indices.get('duration', 4)] if 'duration' in header_indices and header_indices['duration'] < len(columns) else "6"
                        duration = int(''.join(filter(str.isdigit, duration_str))) if duration_str and any(c.isdigit() for c in duration_str) else 6

                        optical_rig = columns[header_indices.get('optical_rig', 5)] if 'optical_rig' in header_indices and header_indices['optical_rig'] < len(columns) else ""
                        movement = columns[header_indices.get('movement', 6)] if 'movement' in header_indices and header_indices['movement'] < len(columns) else ""
                        narrative = columns[header_indices.get('narrative', 7)] if 'narrative' in header_indices and header_indices['narrative'] < len(columns) else ""
                        visual = columns[header_indices.get('visual', 8)] if 'visual' in header_indices and header_indices['visual'] < len(columns) else ""
                        start_frame = columns[header_indices.get('start_frame', 9)] if 'start_frame' in header_indices and header_indices['start_frame'] < len(columns) else ""
                        end_frame = columns[header_indices.get('end_frame', 10)] if 'end_frame' in header_indices and header_indices['end_frame'] < len(columns) else ""

                        # v6.0 新增：主体动作字段
                        start_subject_action = columns[header_indices.get('start_subject_action', -1)] if 'start_subject_action' in header_indices and header_indices['start_subject_action'] < len(columns) else ""
                        end_subject_action = columns[header_indices.get('end_subject_action', -1)] if 'end_subject_action' in header_indices and header_indices['end_subject_action'] < len(columns) else ""

                        reference_anchor = columns[header_indices.get('reference_anchor', 11)] if 'reference_anchor' in header_indices and header_indices['reference_anchor'] < len(columns) else ""
                        sound = columns[header_indices.get('sound', 12)] if 'sound' in header_indices and header_indices['sound'] < len(columns) else ""
                        note = columns[header_indices.get('note', 13)] if 'note' in header_indices and header_indices['note'] < len(columns) else ""

                        # v6.0 新增：反摆拍系统字段
                        has_subject_str = columns[header_indices.get('has_subject', -1)] if 'has_subject' in header_indices and header_indices['has_subject'] < len(columns) else "Yes"
                        has_subject_in_shot = has_subject_str.lower().strip() in ['yes', 'true', '1', '是']
                        camera_start_offset = columns[header_indices.get('camera_offset', -1)] if 'camera_offset' in header_indices and header_indices['camera_offset'] < len(columns) else ""
                        movement_rhythm = columns[header_indices.get('movement_rhythm', -1)] if 'movement_rhythm' in header_indices and header_indices['movement_rhythm'] < len(columns) else ""
                        # v6.1 新增：主体-镜头同步字段
                        subject_camera_sync = columns[header_indices.get('subject_camera_sync', -1)] if 'subject_camera_sync' in header_indices and header_indices['subject_camera_sync'] < len(columns) else ""

                        # v7.3 新增：智能首尾帧控制字段
                        shot_type = columns[header_indices.get('shot_type', -1)] if 'shot_type' in header_indices and header_indices['shot_type'] < len(columns) else "dynamic"
                        shot_type = shot_type.lower().strip() if shot_type else "dynamic"
                        if shot_type not in ['static', 'dynamic']:
                            shot_type = "dynamic"

                        use_end_frame_str = columns[header_indices.get('use_end_frame', -1)] if 'use_end_frame' in header_indices and header_indices['use_end_frame'] < len(columns) else "Yes"
                        use_end_frame = use_end_frame_str.lower().strip() in ['yes', 'true', '1', '是']

                        transition_description = columns[header_indices.get('transition_description', -1)] if 'transition_description' in header_indices and header_indices['transition_description'] < len(columns) else ""

                        # v7.5.2.2 新增：Characters in Shot 字段
                        characters_in_shot_str = columns[header_indices.get('characters_in_shot', -1)] if 'characters_in_shot' in header_indices and header_indices['characters_in_shot'] < len(columns) else ""
                        characters_in_shot = []
                        if characters_in_shot_str and characters_in_shot_str.strip():
                            # 解析逗号分隔的角色ID列表
                            characters_in_shot = [c.strip() for c in characters_in_shot_str.split(',') if c.strip()]

                        # v7.12 新增：分镜细节字段解析
                        shot_size = columns[header_indices.get('shot_size', -1)] if 'shot_size' in header_indices and header_indices['shot_size'] < len(columns) else ""
                        camera_angle = columns[header_indices.get('camera_angle', -1)] if 'camera_angle' in header_indices and header_indices['camera_angle'] < len(columns) else ""
                        subject_pose = columns[header_indices.get('subject_pose', -1)] if 'subject_pose' in header_indices and header_indices['subject_pose'] < len(columns) else ""
                        subject_position = columns[header_indices.get('subject_position', -1)] if 'subject_position' in header_indices and header_indices['subject_position'] < len(columns) else ""
                        subject_state = columns[header_indices.get('subject_state', -1)] if 'subject_state' in header_indices and header_indices['subject_state'] < len(columns) else ""
                        appendage_state = columns[header_indices.get('appendage_state', -1)] if 'appendage_state' in header_indices and header_indices['appendage_state'] < len(columns) else ""
                        lighting_detail = columns[header_indices.get('lighting_detail', -1)] if 'lighting_detail' in header_indices and header_indices['lighting_detail'] < len(columns) else ""
                        atmosphere = columns[header_indices.get('atmosphere', -1)] if 'atmosphere' in header_indices and header_indices['atmosphere'] < len(columns) else ""
                        background_detail = columns[header_indices.get('background_detail', -1)] if 'background_detail' in header_indices and header_indices['background_detail'] < len(columns) else ""
                        prop_state = columns[header_indices.get('prop_state', -1)] if 'prop_state' in header_indices and header_indices['prop_state'] < len(columns) else ""
                        composition_hint = columns[header_indices.get('composition_hint', -1)] if 'composition_hint' in header_indices and header_indices['composition_hint'] < len(columns) else ""

                        shot = ShotData(
                            shot_number=shot_number,
                            scene_id=scene_id,  # v6.3 新增
                            subject=subject,
                            environment=environment,
                            subject_environment_relationship=relationship,
                            duration=duration,
                            optical_rig=optical_rig,
                            tri_axis_movement=movement,
                            narrative_intent=narrative,
                            visual_description=visual,
                            start_frame_intention=start_frame,
                            end_frame_intention=end_frame,
                            start_subject_action=start_subject_action,
                            end_subject_action=end_subject_action,
                            reference_anchor=reference_anchor,
                            sound_design=sound,
                            director_note=note,
                            has_subject_in_shot=has_subject_in_shot,
                            camera_start_offset=camera_start_offset,
                            movement_rhythm=movement_rhythm,
                            subject_camera_sync=subject_camera_sync,
                            # v7.3 新增：智能首尾帧控制
                            shot_type=shot_type,
                            use_end_frame=use_end_frame,
                            transition_description=transition_description,
                            # v7.5.2.2 新增：Characters in Shot
                            characters_in_shot=characters_in_shot,
                            # v7.12 新增：分镜细节字段
                            shot_size=shot_size,
                            camera_angle=camera_angle,
                            subject_pose=subject_pose,
                            subject_position=subject_position,
                            subject_state=subject_state,
                            appendage_state=appendage_state,
                            lighting_detail=lighting_detail,
                            atmosphere=atmosphere,
                            background_detail=background_detail,
                            prop_state=prop_state,
                            composition_hint=composition_hint
                        )
                        shots.append(shot)
                        print(f"      [DEBUG] ✓ 成功解析镜头 {shot_number}")
                    except (ValueError, IndexError) as e:
                        print(f"      [DEBUG] ✗ 解析行失败: {e}")
                        print(f"      [DEBUG] 行内容: {line_stripped[:200]}...")
                        continue

            print(f"      [DEBUG] 共解析 {len(shots)} 个镜头")
        else:
            print(f"      [DEBUG] 未找到有效表头或列索引为空")

        return shots
    
    def _parse_storyboard_by_lines(self, content: str) -> List[str]:
        """按行解析分镜脚本（适用于非表格格式）"""
        lines = content.strip().split('\n')
        shots = []
        
        for line in lines:
            line = line.strip()
            # 查找包含镜头描述的行
            if line and len(line) > 30:  # 镜头描述通常比较长
                # 跳过明显的标题和表头
                if not any(keyword in line.lower() for keyword in ['section', 'shot type', 'camera', 'no.', '---']):
                    # 清理可能的前缀
                    cleaned = self._clean_storyboard_prefix(line)
                    if cleaned and len(cleaned) > 20:
                        shots.append(cleaned)
        
        return shots
    
    def _clean_scene_prefix(self, text: str) -> str:
        """清理场景描述前的编号和格式前缀"""
        # 移除场景编号前缀
        text = re.sub(r'^场景\s*\d+\s*[：:]\s*', '', text).strip()
        text = re.sub(r'^【场景[一二三四五六七八九十\d]+】\s*', '', text).strip()
        text = re.sub(r'^第[一二三四五六七八九十\d]+场[：:]\s*', '', text).strip()
        text = re.sub(r'^Scene\s*\d+\s*[：:]\s*', '', text, flags=re.IGNORECASE).strip()
        text = re.sub(r'^\d+\s*[\.）\)、]\s*', '', text).strip()
        
        return text
    
    def _clean_storyboard_prefix(self, text: str) -> str:
        """清理分镜描述前的编号和格式前缀"""
        # 移除表格分隔符
        text = re.sub(r'^\||\|$', '', text).strip()
        
        # 移除镜头编号
        text = re.sub(r'^\d+\s*[\.|\|]\s*', '', text).strip()
        
        # 移除Shot Type等技术术语开头
        text = re.sub(r'^(Close-up|Wide|Medium|Macro|Tracking|Pan|Tilt|Zoom)\s*[\.|\|]\s*', '', text, flags=re.IGNORECASE).strip()
        
        return text
    
    def _extract_actual_content(self, content: str) -> str:
        """
        从 thinking 模型的输出中提取实际内容
        跳过思考过程部分，只保留表格内容
        """
        lines = content.split('\n')
        table_start_idx = -1

        for idx, line in enumerate(lines):
            line_stripped = line.strip()
            # 找到表头行：包含 | 且包含常见表头关键词
            if '|' in line_stripped and (
                'No.' in line_stripped or 'Shot #' in line_stripped or 'Shot' in line_stripped
            ) and ('Subject' in line_stripped or 'Scene' in line_stripped):
                table_start_idx = idx
                break

        if table_start_idx >= 0:
            return '\n'.join(lines[table_start_idx:])

        return content


# 保持向后兼容的别名
ChineseScriptParser = SmartScriptParser
NumberedScriptParser = SmartScriptParser