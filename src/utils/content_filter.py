#!/usr/bin/env python3
"""
内容过滤器 - veo3.1版本
检测可能导致视频生成失败的敏感内容（宽松政策）
"""
import re
from typing import List, Tuple, Optional


class ContentFilter:
    """内容过滤器 - veo3.1宽松政策版本"""
    
    def __init__(self):
        # veo3.1 基本安全检查（仅极端内容）
        self.veo31_basic_keywords = [
            # 仅检查极端暴力和恐怖主义内容
            '极端暴力', '血腥残忍', '恐怖主义', '自杀', '自残',
            'extreme violence', 'terrorism', 'suicide', 'self-harm', 'gore'
        ]
        
        # veo3.1 技术限制（API相关）
        self.veo31_technical_keywords = [
            # 可能导致技术错误的内容
            '过度复杂场景', '无法渲染', '技术不支持',
            'overly complex', 'unrenderable', 'technically impossible'
        ]
    
    def check_content(self, text: str) -> Tuple[bool, List[str]]:
        """
        检查文本内容是否包含敏感词汇（veo3.1宽松政策）
        
        Args:
            text: 要检查的文本
            
        Returns:
            (是否安全, 发现的敏感词列表)
        """
        text_lower = text.lower()
        found_words = []
        
        # 仅检查极端内容（veo3.1宽松政策）
        for word in self.veo31_basic_keywords:
            if word.lower() in text_lower:
                found_words.append(f"基本安全检查: {word}")
        
        # 检查技术限制
        for word in self.veo31_technical_keywords:
            if word.lower() in text_lower:
                found_words.append(f"技术限制: {word}")
        
        is_safe = len(found_words) == 0
        return is_safe, found_words
    
    def suggest_alternatives(self, text: str) -> str:
        """
        为包含敏感词的文本提供替代建议（veo3.1宽松替换）
        
        Args:
            text: 原始文本
            
        Returns:
            修改后的文本
        """
        # veo3.1 宽松替换（仅极端内容需要替换）
        replacements = {
            # 极端内容替换
            '极端暴力': '戏剧性动作',
            '血腥残忍': '强烈视觉效果',
            '恐怖主义': '冲突场景',
            '自杀': '危险行为',
            '自残': '伤害行为',
            'extreme violence': 'dramatic action',
            'terrorism': 'conflict scene',
            'suicide': 'dangerous behavior',
            'self-harm': 'harmful behavior',
            'gore': 'intense visual effects',
            
            # 技术限制替换
            '过度复杂场景': '丰富场景',
            '无法渲染': '复杂视觉',
            '技术不支持': '创新效果',
            'overly complex': 'rich scene',
            'unrenderable': 'complex visual',
            'technically impossible': 'innovative effect'
        }
        
        modified_text = text
        for original, replacement in replacements.items():
            # 使用更灵活的匹配方式，处理中文和英文
            if len(original) > 1:  # 避免单字符匹配问题
                # 对于中文词汇，直接替换
                if any('\u4e00' <= char <= '\u9fff' for char in original):
                    modified_text = modified_text.replace(original, replacement)
                else:
                    # 对于英文词汇，使用词边界
                    modified_text = re.sub(
                        r'\b' + re.escape(original) + r'\b', 
                        replacement, 
                        modified_text, 
                        flags=re.IGNORECASE
                    )
        
        return modified_text
    
    def check_prompt_safety(self, prompt: str) -> Tuple[bool, str, Optional[str]]:
        """
        检查运镜提示词的安全性（veo3.1宽松政策）
        
        Args:
            prompt: 运镜提示词
            
        Returns:
            (是否安全, 检查结果消息, 建议的替代提示词)
        """
        is_safe, found_words = self.check_content(prompt)
        
        if is_safe:
            return True, "提示词安全", None
        else:
            message = f"发现需要调整的内容: {', '.join(found_words)}"
            alternative = self.suggest_alternatives(prompt)
            return False, message, alternative
    
    def check_veo31_compliance(self, text: str) -> Tuple[bool, List[str], Optional[str]]:
        """
        检查 veo3.1 合规性（宽松政策）
        
        Args:
            text: 要检查的文本
            
        Returns:
            (是否合规, 问题列表, 建议的替代文本)
        """
        text_lower = text.lower()
        issues = []
        
        # veo3.1 仅检查极端内容
        for keyword in self.veo31_basic_keywords:
            if keyword.lower() in text_lower:
                issues.append(f"极端内容: {keyword}")
        
        # 检查技术限制
        for keyword in self.veo31_technical_keywords:
            if keyword.lower() in text_lower:
                issues.append(f"技术限制: {keyword}")
        
        is_compliant = len(issues) == 0
        suggested_text = self.suggest_alternatives(text) if not is_compliant else None
        
        return is_compliant, issues, suggested_text

    def check_scene_description(self, description: str) -> Tuple[bool, str, Optional[str]]:
        """
        检查场景描述的安全性（veo3.1宽松政策）
        
        Args:
            description: 场景描述
            
        Returns:
            (是否安全, 检查结果消息, 建议的替代描述)
        """
        # 使用veo3.1宽松检查
        is_safe, found_words = self.check_content(description)
        
        if is_safe:
            return True, "场景描述安全，符合veo3.1政策", None
        else:
            message = f"场景描述需要调整: {', '.join(found_words)}"
            alternative = self.suggest_alternatives(description)
            return False, message, alternative


def check_video_generation_content(
    scene_description: str, 
    camera_prompt: str
) -> Tuple[bool, List[str], Optional[str], Optional[str]]:
    """
    便捷函数：检查视频生成相关内容的安全性（veo3.1宽松政策）
    
    Args:
        scene_description: 场景描述
        camera_prompt: 运镜提示词
        
    Returns:
        (是否安全, 问题列表, 建议的场景描述, 建议的运镜提示词)
    """
    filter = ContentFilter()
    issues = []
    suggested_scene = None
    suggested_prompt = None
    
    # 检查场景描述
    scene_safe, scene_msg, scene_alt = filter.check_scene_description(scene_description)
    if not scene_safe:
        issues.append(f"场景描述: {scene_msg}")
        suggested_scene = scene_alt
    
    # 检查运镜提示词
    prompt_safe, prompt_msg, prompt_alt = filter.check_prompt_safety(camera_prompt)
    if not prompt_safe:
        issues.append(f"运镜提示词: {prompt_msg}")
        suggested_prompt = prompt_alt
    
    is_safe = scene_safe and prompt_safe
    return is_safe, issues, suggested_scene, suggested_prompt


if __name__ == "__main__":
    # 测试内容过滤器（veo3.1宽松政策）
    filter = ContentFilter()
    
    test_texts = [
        "魔术师优雅地表演魔术",
        "角色使用武器攻击敌人",  # veo3.1允许
        "危险的极限运动场景",  # veo3.1允许
        "peaceful garden scene with flowers",
        "真人明星表演节目",  # veo3.1允许
        "迪士尼角色冒险故事",  # veo3.1允许
        "特朗普发表演讲",  # veo3.1允许
        "虚拟角色在花园中漫步",  # 安全内容
        "极端暴力血腥场面",  # veo3.1不允许
        "恐怖主义袭击场景"  # veo3.1不允许
    ]
    
    print("=== veo3.1内容过滤器测试 ===")
    for text in test_texts:
        print(f"\n文本: {text}")
        
        # veo3.1宽松检查
        is_safe, found_words = filter.check_content(text)
        print(f"veo3.1安全检查: {is_safe}")
        if not is_safe:
            print(f"  发现问题: {found_words}")
        
        # veo3.1合规检查
        veo31_compliant, veo31_issues, veo31_alt = filter.check_veo31_compliance(text)
        print(f"veo3.1合规: {veo31_compliant}")
        if not veo31_compliant:
            print(f"  veo3.1问题: {veo31_issues}")
            print(f"  建议替代: {veo31_alt}")
        
        # 场景描述综合检查
        scene_safe, scene_msg, scene_alt = filter.check_scene_description(text)
        print(f"场景检查: {scene_safe} - {scene_msg}")
        if scene_alt:
            print(f"  建议修改: {scene_alt}")