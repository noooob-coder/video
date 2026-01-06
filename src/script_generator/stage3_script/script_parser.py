"""
剧本解析器实现

负责将LLM生成的原始文本解析为结构化的场景列表
遵循单一职责原则：只负责解析逻辑
"""
from typing import List
import re

from ...interfaces import IScriptParser


class ChineseScriptParser(IScriptParser):
    """
    中文剧本解析器

    解析"场景X："格式的中文剧本
    """

    # 场景匹配模式
    SCENE_PATTERN = re.compile(r'^场景\s*\d+\s*[：:](.+)$', re.MULTILINE)

    def parse(self, content: str) -> List[str]:
        """
        解析剧本内容，提取场景列表

        Args:
            content: 原始剧本文本

        Returns:
            场景描述列表
        """
        scenes = []
        lines = content.strip().split('\n')

        for line in lines:
            line = line.strip()
            scene_desc = self._extract_scene(line)
            if scene_desc:
                scenes.append(scene_desc)

        return scenes

    def _extract_scene(self, line: str) -> str:
        """
        从单行文本中提取场景描述

        Args:
            line: 单行文本

        Returns:
            场景描述，如果不是场景行则返回空字符串
        """
        # 支持"场景1："和"场景1:"两种格式
        if line.startswith('场景') and ('：' in line or ':' in line):
            separator = '：' if '：' in line else ':'
            parts = line.split(separator, 1)
            if len(parts) > 1:
                return parts[1].strip()

        return ""


class NumberedScriptParser(IScriptParser):
    """
    编号剧本解析器

    解析"1. "或"1) "格式的剧本
    """

    def parse(self, content: str) -> List[str]:
        """
        解析剧本内容，提取场景列表

        Args:
            content: 原始剧本文本

        Returns:
            场景描述列表
        """
        scenes = []
        lines = content.strip().split('\n')

        for line in lines:
            line = line.strip()
            scene_desc = self._extract_scene(line)
            if scene_desc:
                scenes.append(scene_desc)

        return scenes

    def _extract_scene(self, line: str) -> str:
        """
        从单行文本中提取场景描述

        Args:
            line: 单行文本

        Returns:
            场景描述
        """
        # 匹配 "1. " 或 "1) " 格式
        match = re.match(r'^\d+[\.\)]\s*(.+)$', line)
        if match:
            return match.group(1).strip()

        return ""
