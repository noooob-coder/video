"""
智能主体分析器
使用LLM分析剧本内容，识别主要主体类型和特征
"""
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
import json
from .llm_provider import LangChainLLMProvider
from ..models import Script


@dataclass
class SubjectAnalysis:
    """主体分析结果"""
    subject_type: str  # character, creature, object, location, vehicle, abstract, none
    subject_name: str  # 主体名称
    key_features: List[str]  # 关键特征
    visual_description: str  # 视觉描述
    consistency_requirements: List[str]  # 一致性要求
    reference_layout: str  # 参考视图布局类型
    confidence: float  # 识别置信度
    has_main_subject: bool  # 是否存在需要一致性的主体


class SubjectAnalyzer:
    """智能主体分析器"""
    
    def __init__(self, llm_provider: Optional[LangChainLLMProvider] = None):
        """初始化分析器"""
        self.llm_provider = llm_provider or LangChainLLMProvider("conceptual_designer")
    
    def analyze_main_subject(self, script: Script) -> SubjectAnalysis:
        """
        分析剧本中的主要主体
        
        Args:
            script: 剧本对象
            
        Returns:
            主体分析结果
        """
        # 构建分析提示词
        analysis_prompt = self._build_analysis_prompt(script)
        
        # 调用LLM进行分析
        from langchain_core.messages import SystemMessage, HumanMessage
        messages = [
            SystemMessage(content=self._get_system_prompt()),
            HumanMessage(content=analysis_prompt)
        ]
        
        response = self.llm_provider.invoke(messages)
        
        # 解析LLM响应
        analysis = self._parse_analysis_response(response, script)
        
        return analysis
    
    def _get_system_prompt(self) -> str:
        """获取系统提示词"""
        return """You are a professional visual content analyst specializing in analyzing main subjects in scripts that need to maintain visual consistency.

Your tasks are:
1. Identify the most important subjects in the script that appear in multiple scenes
2. Determine subject types and key characteristics
3. Provide detailed visual descriptions and consistency requirements

Subject Type Definitions:
- character: Human characters (humans, anthropomorphic characters, virtual characters)
- creature: Living beings (animals, monsters, aliens, mythical creatures)
- object: Objects (robots, weapons, artifacts, vehicles, buildings)
- location: Places (planets, cities, specific locations)
- vehicle: Transportation (spaceships, cars, airplanes)
- abstract: Abstract concepts (energy bodies, phenomena, conceptual entities)
- none: No subject (pure environmental descriptions, abstract scenes, content not requiring consistency)

CRITICAL Judgment Criteria:
- If the SAME subject (person, character, object, creature) appears in MULTIPLE scenes/shots → MUST identify it and choose the appropriate type
- Even if the subject's appearance or state changes across scenes, if it's the SAME entity, it needs consistency
- Examples that NEED consistency:
  * A conductor appearing in multiple shots (even in different poses/locations) → character
  * A robot appearing throughout the story → object or character
  * A specific vehicle used in multiple scenes → vehicle
  * A recurring creature → creature
- Examples that DON'T need consistency:
  * Pure landscape descriptions with no recurring elements → none
  * Abstract emotions or weather changes → none
  * Each scene shows completely different, unrelated subjects → none

IMPORTANT: Be PROACTIVE in identifying subjects. If you see repeated mentions of the same entity (like "conductor", "character", "person", "robot"), it DEFINITELY needs visual consistency.

Please reply in JSON format with the following fields:
{
    "subject_type": "type",
    "subject_name": "subject name",
    "key_features": ["feature1", "feature2", "feature3"],
    "visual_description": "detailed visual description",
    "consistency_requirements": ["requirement1", "requirement2"],
    "reference_layout": "reference view layout type",
    "confidence": 0.95,
    "has_main_subject": true
}

reference_layout options:
- "character_turnaround": Character turnaround views (for human/humanoid characters)
- "creature_study": Creature study images (for animals/creatures)
- "object_technical": Object technical drawings (for objects/robots)
- "location_overview": Location overview images (for places)
- "vehicle_blueprint": Vehicle blueprints (for vehicles)
- "abstract_concept": Abstract concept images (for abstract concepts)
- "none": No reference view needed (only when subject_type is none)"""

    def _build_analysis_prompt(self, script: Script) -> str:
        """构建分析提示词"""
        # 优先使用结构化镜头数据（包含完整的主体信息）
        if script.shots and len(script.shots) > 0:
            shots_info = []
            for i, shot in enumerate(script.shots, 1):
                shot_desc = f"{i}. 主体: {shot.subject[:100]}..."
                if hasattr(shot, 'environment') and shot.environment:
                    shot_desc += f"\n   环境: {shot.environment[:100]}..."
                shots_info.append(shot_desc)
            
            shots_text = "\n".join(shots_info)
            
            return f"""Please analyze the following script to determine if there are subjects that need to maintain visual consistency across multiple scenes:

Script Theme: {script.theme}

Structured Shot Information (with detailed subject descriptions):
{shots_text}

Full Script Content:
{script.content[:1000]}...

Please carefully analyze:
1. Does this script contain subjects that need to maintain visual consistency across multiple scenes?
2. The "Subject" field in each shot describes the main subject - if the same subject appears in multiple shots, it DEFINITELY needs consistency
3. What type is this subject? (character, creature, object, location, vehicle, abstract concept)

IMPORTANT: If you see the same subject (like "conductor", "character", "person") appearing in multiple shots, you MUST identify it as needing visual consistency and choose the appropriate type.

Judgment Criteria:
- Same subject appearing in multiple shots → MUST choose corresponding type and set has_main_subject=true
- Clear characters, objects, creatures appearing repeatedly → choose corresponding type
- Pure landscape descriptions with no recurring elements → choose "none"

Please reply with analysis results in JSON format."""
        
        # 回退到使用scenes（如果没有结构化数据）
        else:
            return f"""Please analyze the following script to determine if there are subjects that need to maintain visual consistency across multiple scenes:

Script Theme: {script.theme}

Script Content:
{script.content}

Scene List:
{chr(10).join([f"{i+1}. {scene}" for i, scene in enumerate(script.scenes)])}

Please carefully analyze:
1. Does this script contain subjects that need to maintain visual consistency across multiple scenes?
2. If so, what type is this subject? (character, creature, object, location, vehicle, abstract concept)
3. If there is no clear subject, is it pure environmental description, abstract scene, or conceptual content?

Judgment Criteria:
- Clear characters, objects, creatures, etc. that need to maintain consistent appearance across different scenes → choose corresponding type
- Pure landscape descriptions, weather changes, emotional expressions, abstract concepts → choose "none"
- Each scene is an independent environment with no recurring visual elements → choose "none"

Please reply with analysis results in JSON format."""

    def _parse_analysis_response(self, response: str, script: Script) -> SubjectAnalysis:
        """解析LLM分析响应"""
        try:
            # 尝试提取JSON
            json_start = response.find('{')
            json_end = response.rfind('}') + 1
            
            if json_start != -1 and json_end > json_start:
                json_str = response[json_start:json_end]
                data = json.loads(json_str)
                
                return SubjectAnalysis(
                    subject_type=data.get('subject_type', 'none'),
                    subject_name=data.get('subject_name', f'{script.theme}中的内容'),
                    key_features=data.get('key_features', []),
                    visual_description=data.get('visual_description', ''),
                    consistency_requirements=data.get('consistency_requirements', []),
                    reference_layout=data.get('reference_layout', 'none'),
                    confidence=data.get('confidence', 0.8),
                    has_main_subject=data.get('has_main_subject', data.get('subject_type', 'none') != 'none')
                )
            else:
                # JSON解析失败，使用备用解析
                return self._fallback_parse(response, script)
                
        except json.JSONDecodeError:
            # JSON解析失败，使用备用解析
            return self._fallback_parse(response, script)
    
    def _fallback_parse(self, response: str, script: Script) -> SubjectAnalysis:
        """备用解析方法"""
        response_lower = response.lower()
        
        # 首先检查是否明确表示无主体
        if any(phrase in response_lower for phrase in [
            '无主体', '没有主体', 'no subject', 'no main subject', 
            '纯环境', '抽象场景', 'abstract scene', 'environment only',
            '无需一致性', 'no consistency needed'
        ]):
            return SubjectAnalysis(
                subject_type='none',
                subject_name='无特定主体',
                key_features=['环境描述', '抽象内容'],
                visual_description='无需特定主体的视觉一致性',
                consistency_requirements=[],
                reference_layout='none',
                confidence=0.7,
                has_main_subject=False
            )
        
        # 简单的类型识别
        if any(word in response_lower for word in ['角色', '人物', '主角', 'character', 'person', 'protagonist']):
            subject_type = 'character'
            reference_layout = 'character_turnaround'
            has_subject = True
        elif any(word in response_lower for word in ['动物', '生物', '怪物', 'creature', 'monster', 'beast']):
            subject_type = 'creature'
            reference_layout = 'creature_study'
            has_subject = True
        elif any(word in response_lower for word in ['机器', '物体', '武器', 'robot', 'object', 'weapon']):
            subject_type = 'object'
            reference_layout = 'object_technical'
            has_subject = True
        elif any(word in response_lower for word in ['地点', '场所', '星球', 'location', 'place', 'planet']):
            subject_type = 'location'
            reference_layout = 'location_overview'
            has_subject = True
        elif any(word in response_lower for word in ['载具', '飞船', '汽车', 'vehicle', 'ship', 'car']):
            subject_type = 'vehicle'
            reference_layout = 'vehicle_blueprint'
            has_subject = True
        else:
            # 默认判断为无主体（更保守的选择）
            subject_type = 'none'
            reference_layout = 'none'
            has_subject = False
        
        return SubjectAnalysis(
            subject_type=subject_type,
            subject_name=f'{script.theme}中的主体' if has_subject else '无特定主体',
            key_features=['基于剧本内容的主体'] if has_subject else ['环境或抽象内容'],
            visual_description=f'剧本《{script.theme}》中的主要{subject_type}' if has_subject else '无需特定主体一致性',
            consistency_requirements=['保持视觉一致性', '维持关键特征'] if has_subject else [],
            reference_layout=reference_layout,
            confidence=0.6,
            has_main_subject=has_subject
        )

    def generate_detailed_description(self, analysis: SubjectAnalysis, script: Script) -> str:
        """
        基于分析结果生成详细的主体描述
        
        Args:
            analysis: 主体分析结果
            script: 剧本对象
            
        Returns:
            详细的主体描述
        """
        base_description = f"剧本《{script.theme}》中的{analysis.subject_name}"
        
        if analysis.key_features:
            features_str = "，".join(analysis.key_features)
            detailed_description = f"{base_description}，类型：{analysis.subject_type}，特征：{features_str}"
        else:
            detailed_description = f"{base_description}，类型：{analysis.subject_type}"
        
        if analysis.visual_description:
            detailed_description += f"。视觉描述：{analysis.visual_description}"
        
        return detailed_description