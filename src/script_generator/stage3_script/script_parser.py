"""
剧本解析器实现

负责将LLM生成的原始文本解析为结构化的场景列表
支持多种格式：
- 场景1：xxx / 场景1:xxx
- Scene 1: xxx
- 1. xxx / 1) xxx
- 【场景一】xxx
- 第一场：xxx
- 段落分割（fallback）
"""
from typing import List, Optional
import re

from ...interfaces import IScriptParser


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
        支持单段式（9镜头）
        
        Args:
            content: 分镜脚本内容（包含markdown表格）
            
        Returns:
            镜头描述列表（按顺序排列）
            
        Raises:
            ValueError: 如果无法解析出足够的镜头
        """
        if not content or not content.strip():
            raise ValueError("剧本内容为空")
        
        content = content.strip()
        shots = []
        
        # 尝试解析markdown表格格式
        shots = self._parse_markdown_tables(content)
        if shots and len(shots) >= 7:  # 至少7个镜头（简化版支持9镜头）
            print(f"      ✓ 表格解析成功，提取到{len(shots)}个镜头")
            return shots
        
        # 如果表格解析失败，尝试按行解析
        shots = self._parse_storyboard_by_lines(content)
        if shots and len(shots) >= 7:
            print(f"      ✓ 按行解析成功，提取到{len(shots)}个镜头")
            return shots
        
        # 解析失败，抛出错误
        error_msg = f"❌ 分镜脚本解析失败！只提取到{len(shots)}个镜头，需要至少7个镜头。"
        error_msg += "\n请检查剧本生成器是否正确生成了单段式分镜脚本（9镜头）。"
        error_msg += f"\n\n剧本内容预览:\n{content[:500]}..."
        print(error_msg)
        raise ValueError(error_msg)
    
    def _parse_markdown_tables(self, content: str) -> List[str]:
        """解析markdown表格格式的分镜脚本，返回Visual Description列表"""
        shots = []
        
        # 查找所有表格行（包含 | 分隔符的行）
        lines = content.split('\n')
        
        # 首先找到表头行，确定各列的位置
        header_line = None
        header_indices = {}
        
        for line in lines:
            line_stripped = line.strip()
            if '|' in line_stripped and ('No.' in line_stripped or 'Subject' in line_stripped):
                header_line = line_stripped
                # 解析表头，找到各列的索引
                columns = [col.strip() for col in line_stripped.split('|')]
                columns = [col for col in columns if col]
                
                for idx, col in enumerate(columns):
                    if 'No.' in col:
                        header_indices['no'] = idx
                    elif 'Subject' in col:
                        header_indices['subject'] = idx
                    elif 'Environment' in col:
                        header_indices['environment'] = idx
                    elif 'Visual Description' in col:
                        header_indices['visual'] = idx
                    elif 'Narrative Intent' in col:
                        header_indices['narrative'] = idx
                break
        
        # 如果找到了表头，按照表头位置解析数据行
        if header_line:
            for line in lines:
                line_stripped = line.strip()
                # 跳过表头行、分隔符行和空行
                if not line_stripped or '|' not in line_stripped:
                    continue
                if line_stripped.startswith('|---') or 'No.' in line_stripped or 'Subject' in line_stripped:
                    continue
                
                # 分割表格列
                columns = [col.strip() for col in line_stripped.split('|')]
                columns = [col for col in columns if col]
                
                # 需要至少有足够的列
                if len(columns) >= 3:  # 至少需要3列（降低要求，更灵活）
                    # 优先使用 Visual Description 列
                    visual_desc = None
                    
                    if 'visual' in header_indices and header_indices['visual'] < len(columns):
                        visual_desc = columns[header_indices['visual']]
                    elif 'narrative' in header_indices and header_indices['narrative'] < len(columns):
                        # 如果没有 Visual Description，使用 Narrative Intent
                        visual_desc = columns[header_indices['narrative']]
                    else:
                        # 最后的fallback：找最长的列
                        visual_desc = max(columns, key=len) if columns else None
                    
                    if visual_desc and len(visual_desc) > 20:
                        shots.append(visual_desc)
        
        # 如果表头解析失败，使用备用方法
        if not shots:
            for line in lines:
                line = line.strip()
                # 跳过表头分隔符和表头行
                if '|' in line and not line.startswith('|---') and not ('No.' in line or 'Shot Type' in line or 'Visual Description' in line):
                    # 分割表格列
                    columns = [col.strip() for col in line.split('|')]
                    
                    # 过滤掉空列
                    columns = [col for col in columns if col]
                    
                    # 至少需要3列
                    if len(columns) >= 3:
                        # 查找Visual Description列（通常是最长的那一列）
                        visual_desc = None
                        max_length = 0
                        
                        for col in columns:
                            # 跳过编号列和技术术语列
                            if col.isdigit() or len(col) < 15:
                                continue
                            if any(keyword in col for keyword in ['Close-up', 'Wide', 'Medium', 'Macro', 'Tracking', 'Pan', 'Tilt', 'Zoom', 'Static']):
                                continue
                            if any(keyword in col for keyword in ['seconds', 'sec', 's']):
                                continue
                            
                            # 选择最长的描述性文本
                            if len(col) > max_length:
                                max_length = len(col)
                                visual_desc = col
                        
                        if visual_desc and len(visual_desc) > 20:
                            shots.append(visual_desc)
        
        return shots
    
    def parse_structured_shots(self, content: str) -> List:
        """
        解析分镜脚本，提取结构化的镜头数据（v3.5 Subject & Environment First）
        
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
        
        content = content.strip()
        shots = []
        
        # 尝试解析markdown表格格式
        shots = self._parse_markdown_tables_structured(content)
        if shots and len(shots) >= 7:  # 至少7个镜头
            print(f"      ✓ 结构化表格解析成功，提取到{len(shots)}个镜头")
            return shots
        
        # 解析失败，抛出错误
        error_msg = f"❌ 结构化分镜脚本解析失败！只提取到{len(shots)}个镜头，需要至少7个镜头。"
        error_msg += "\n请检查剧本生成器是否正确生成了包含所有列的分镜脚本。"
        error_msg += f"\n\n剧本内容预览:\n{content[:500]}..."
        print(error_msg)
        raise ValueError(error_msg)
    
    def _parse_markdown_tables_structured(self, content: str) -> List:
        """解析markdown表格格式，返回结构化的ShotData对象列表"""
        from ...models import ShotData
        
        shots = []
        lines = content.split('\n')
        
        # 首先找到表头行，确定各列的位置
        header_line = None
        header_indices = {}
        
        for line in lines:
            line_stripped = line.strip()
            if '|' in line_stripped and ('No.' in line_stripped or 'Subject' in line_stripped):
                header_line = line_stripped
                # 解析表头，找到各列的索引
                columns = [col.strip() for col in line_stripped.split('|')]
                columns = [col for col in columns if col]
                
                for idx, col in enumerate(columns):
                    col_lower = col.lower()
                    if 'no.' in col_lower or col_lower == 'no':
                        header_indices['no'] = idx
                    elif 'subject' in col_lower:
                        header_indices['subject'] = idx
                    elif 'environment' in col_lower:
                        header_indices['environment'] = idx
                    elif 'subject-environment' in col_lower or 'relationship' in col_lower:
                        header_indices['relationship'] = idx
                    elif 'duration' in col_lower:
                        header_indices['duration'] = idx
                    elif 'shot type' in col_lower:
                        header_indices['shot_type'] = idx
                    elif 'tri-axis' in col_lower or 'movement' in col_lower:
                        header_indices['movement'] = idx
                    elif 'narrative' in col_lower or 'intent' in col_lower:
                        header_indices['narrative'] = idx
                    elif 'visual' in col_lower or 'description' in col_lower:
                        header_indices['visual'] = idx
                    elif 'end frame' in col_lower or 'intention' in col_lower:
                        header_indices['end_frame'] = idx
                    elif 'sound' in col_lower:
                        header_indices['sound'] = idx
                    elif 'director' in col_lower or 'note' in col_lower:
                        header_indices['note'] = idx
                break
        
        # 如果找到了表头，按照表头位置解析数据行
        if header_line and header_indices:
            for line in lines:
                line_stripped = line.strip()
                # 跳过表头行、分隔符行和空行
                if not line_stripped or '|' not in line_stripped:
                    continue
                if line_stripped.startswith('|---') or 'No.' in line_stripped or 'Subject' in line_stripped:
                    continue
                
                # 分割表格列
                columns = [col.strip() for col in line_stripped.split('|')]
                columns = [col for col in columns if col]
                
                # 需要至少有足够的列
                if len(columns) >= 9:  # 至少需要9列
                    try:
                        # 安全地获取各列数据
                        shot_number = int(columns[header_indices.get('no', 0)]) if header_indices.get('no', 0) < len(columns) else len(shots) + 1
                        subject = columns[header_indices.get('subject', 1)] if header_indices.get('subject', 1) < len(columns) else ""
                        environment = columns[header_indices.get('environment', 2)] if header_indices.get('environment', 2) < len(columns) else ""
                        relationship = columns[header_indices.get('relationship', 3)] if header_indices.get('relationship', 3) < len(columns) else ""
                        
                        # 解析 duration（可能包含"seconds"或"s"）
                        duration_str = columns[header_indices.get('duration', 4)] if header_indices.get('duration', 4) < len(columns) else "6"
                        duration = int(''.join(filter(str.isdigit, duration_str))) if duration_str else 6
                        
                        optical_rig = columns[header_indices.get('optical_rig', 5)] if header_indices.get('optical_rig', 5) < len(columns) else ""
                        movement = columns[header_indices.get('movement', 6)] if header_indices.get('movement', 6) < len(columns) else ""
                        narrative = columns[header_indices.get('narrative', 7)] if header_indices.get('narrative', 7) < len(columns) else ""
                        visual = columns[header_indices.get('visual', 8)] if header_indices.get('visual', 8) < len(columns) else ""
                        end_frame = columns[header_indices.get('end_frame', 9)] if header_indices.get('end_frame', 9) < len(columns) else ""
                        sound = columns[header_indices.get('sound', 10)] if header_indices.get('sound', 10) < len(columns) else ""
                        note = columns[header_indices.get('note', 11)] if header_indices.get('note', 11) < len(columns) else ""
                        
                        shot = ShotData(
                            shot_number=shot_number,
                            subject=subject,
                            environment=environment,
                            subject_environment_relationship=relationship,
                            duration=duration,
                            optical_rig=optical_rig,
                            tri_axis_movement=movement,
                            narrative_intent=narrative,
                            visual_description=visual,
                            end_frame_intention=end_frame,
                            sound_design=sound,
                            director_note=note
                        )
                        shots.append(shot)
                    except (ValueError, IndexError) as e:
                        # 跳过无法解析的行
                        continue
        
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


# 保持向后兼容的别名
ChineseScriptParser = SmartScriptParser
NumberedScriptParser = SmartScriptParser