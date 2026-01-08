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
    
    def _clean_scene_prefix(self, text: str) -> str:
        """清理场景描述前的编号前缀"""
        # 移除各种前缀格式
        prefixes = [
            r'^场景\s*\d+\s*[：:]\s*',
            r'^【场景[一二三四五六七八九十\d]+】\s*',
            r'^第[一二三四五六七八九十\d]+场[：:]\s*',
            r'^Scene\s*\d+\s*[：:]\s*',
            r'^\d+\s*[\.）\)、]\s*',
        ]
        
        result = text
        for prefix in prefixes:
            result = re.sub(prefix, '', result, flags=re.IGNORECASE)
        
        return result.strip()


# 保持向后兼容的别名
ChineseScriptParser = SmartScriptParser
NumberedScriptParser = SmartScriptParser
