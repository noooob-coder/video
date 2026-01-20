"""
摄影器材选择器
使用大模型智能选择合适的虚拟摄影器材配置
"""
from typing import Optional, Dict, Any, List
import yaml
import os
from pathlib import Path
from pydantic import BaseModel, Field
import logging
import json

from langchain_openai import ChatOpenAI
from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.prompts import PromptTemplate

from ..models import Script

logger = logging.getLogger(__name__)


class CameraRigSelection(BaseModel):
    """器材选择结果（结构化输出）"""
    rig_type: str = Field(description="选择的器材类型：hollywood_cinema, indie_vintage, action_sport, lofi_retro")
    reasoning: str = Field(description="选择理由，解释为什么这个器材最适合")
    confidence: float = Field(description="置信度评分，0-1之间，表示选择的确定程度")
    focal_length_preference: str = Field(description="推荐的焦距类型：ultra_wide, wide, standard, portrait, telephoto")
    aperture_preference: str = Field(description="推荐的光圈类型：shallow_dof, medium_dof, deep_focus")


class CameraRigConfig(BaseModel):
    """摄影器材配置"""
    rig_type: str  # hollywood_cinema, indie_vintage, action_sport, lofi_retro
    name: str
    camera: str
    lens: List[str]
    film_stock: Optional[str] = None
    shutter: Optional[str] = None
    texture: Optional[List[str]] = None
    aspect_ratio: str
    description: str
    
    # 光学参数
    focal_length: Optional[str] = None
    aperture: Optional[str] = None


class CameraRigSelector:
    """摄影器材选择器 - 使用大模型智能选择"""
    
    def __init__(self, config_path: Optional[str] = None):
        """
        初始化摄影器材选择器
        
        Args:
            config_path: 器材库配置文件路径
        """
        if config_path is None:
            config_path = Path(__file__).parent.parent.parent / "config" / "camera_rigs.yaml"
        
        with open(config_path, 'r', encoding='utf-8') as f:
            self.camera_rigs_config = yaml.safe_load(f)
        
        self.rigs = self.camera_rigs_config['virtual_camera_rigs']
        self.optical_params = self.camera_rigs_config['optical_parameters']
        
        # 初始化 LLM（使用项目配置的 OpenAI）
        self._init_llm()
        
        print("  ✓ 摄影器材选择器初始化完成（使用大模型智能选择）")
    
    def _init_llm(self):
        """初始化大模型"""
        # 读取主配置文件
        main_config_path = Path(__file__).parent.parent.parent / "config" / "config.yaml"
        with open(main_config_path, 'r', encoding='utf-8') as f:
            main_config = yaml.safe_load(f)
        
        # 获取 OpenAI 配置
        openai_config = main_config['api_sources']['openai']
        base_url = openai_config['base_url']
        api_key_env = openai_config['api_key_env']
        api_key = os.getenv(api_key_env)
        
        # 使用 script_generator 的模型配置
        model_config = main_config['modules']['script_generator']
        model_name = model_config['model']
        
        # 初始化 ChatOpenAI
        self.llm = ChatOpenAI(
            model=model_name,
            openai_api_base=base_url,
            openai_api_key=api_key,
            temperature=0.3,  # 较低温度，确保选择稳定
            max_tokens=1000
        )
        
        logger.info(f"器材选择器使用模型: {model_name}")
    
    def select_rig_for_script(self, script: Script) -> CameraRigConfig:
        """
        使用大模型智能选择摄影器材
        
        Args:
            script: 剧本对象
            
        Returns:
            CameraRigConfig: 选择的器材配置
        """
        print("\n🎥 开始智能选择摄影器材（使用大模型分析）...")
        
        try:
            # 使用大模型进行智能选择
            selection = self._select_with_llm(script)
            
            # 构建完整配置
            rig_config = self._build_rig_config_from_selection(selection, script)
            
            print(f"   ✓ 选择器材: {rig_config.name}")
            print(f"   📷 摄影机: {rig_config.camera}")
            print(f"   🔍 镜头: {', '.join(rig_config.lens)}")
            print(f"   📐 画幅: {rig_config.aspect_ratio}")
            print(f"   💡 理由: {selection.reasoning[:100]}...")
            print(f"   📊 置信度: {selection.confidence:.2f}")
            
            return rig_config
            
        except Exception as e:
            logger.error(f"大模型选择失败，回退到规则匹配: {e}")
            print(f"   ⚠️ 大模型选择失败，使用备用方案")
            # 回退到原有的关键词匹配方法
            return self._select_with_keywords(script)
    
    def _select_with_llm(self, script: Script) -> CameraRigSelection:
        """
        使用大模型进行智能选择
        
        Args:
            script: 剧本对象
            
        Returns:
            CameraRigSelection: 选择结果
        """
        # 创建输出解析器
        parser = PydanticOutputParser(pydantic_object=CameraRigSelection)
        
        # 构建器材描述
        rigs_description = self._build_rigs_description()
        
        # 构建提示词模板
        prompt_template = """You are a professional cinematographer with extensive experience in camera equipment selection. 
Analyze the following script and select the most appropriate camera rig from the available options.

SCRIPT INFORMATION:
Theme: {theme}
Style: {style}
Content Preview: {content_preview}

AVAILABLE CAMERA RIGS:
{rigs_description}

OPTICAL PARAMETERS:
Focal Lengths: ultra_wide (12-16mm), wide (24-35mm), standard (50mm), portrait (85mm), telephoto (135-200mm)
Apertures: shallow_dof (f/1.4-2.8), medium_dof (f/4-5.6), deep_focus (f/11-16)

INSTRUCTIONS:
1. Analyze the script's theme, style, and content
2. Consider the narrative tone, visual requirements, and production style
3. Select the camera rig that best matches the script's needs
4. Provide clear reasoning for your choice
5. Recommend appropriate focal length and aperture settings
6. Give a confidence score (0-1) for your selection

{format_instructions}

Respond with a valid JSON object only."""

        # 创建提示词
        prompt = PromptTemplate(
            template=prompt_template,
            input_variables=["theme", "style", "content_preview", "rigs_description"],
            partial_variables={"format_instructions": parser.get_format_instructions()}
        )
        
        # 准备输入数据
        content_preview = script.content[:500] if hasattr(script, 'content') and script.content else "No content available"
        style = script.style if hasattr(script, 'style') and script.style else "Not specified"
        
        # 格式化提示词
        formatted_prompt = prompt.format(
            theme=script.theme,
            style=style,
            content_preview=content_preview,
            rigs_description=rigs_description
        )
        
        # 调用大模型
        response = self.llm.invoke(formatted_prompt)
        
        # 解析响应
        try:
            selection = parser.parse(response.content)
        except Exception as e:
            # 如果解析失败，尝试提取 JSON
            logger.warning(f"解析失败，尝试提取 JSON: {e}")
            import re
            
            # 尝试提取 JSON 对象
            json_match = re.search(r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}', response.content, re.DOTALL)
            if json_match:
                json_str = json_match.group()
                try:
                    selection_dict = json.loads(json_str)
                    
                    # 检查是否是 schema 格式（包含 description 和 properties）
                    if 'properties' in selection_dict and isinstance(selection_dict.get('properties'), dict):
                        # 这是 schema，不是实际数据
                        logger.warning("检测到 schema 格式，尝试从 properties 提取数据")
                        
                        # 从 properties 中提取实际值
                        properties = selection_dict['properties']
                        actual_data = {}
                        
                        # 尝试从每个 property 中提取值
                        for key in ['rig_type', 'reasoning', 'confidence', 'focal_length_preference', 'aperture_preference']:
                            if key in properties:
                                prop = properties[key]
                                if isinstance(prop, dict):
                                    # 如果是字典，尝试提取值
                                    if 'default' in prop:
                                        actual_data[key] = prop['default']
                                    elif 'example' in prop:
                                        actual_data[key] = prop['example']
                                    # 如果都没有，根据 key 设置默认值
                                    elif key == 'rig_type':
                                        actual_data[key] = 'hollywood_cinema'
                                    elif key == 'reasoning':
                                        actual_data[key] = 'Default selection based on script analysis'
                                    elif key == 'confidence':
                                        actual_data[key] = 0.8
                                    elif key == 'focal_length_preference':
                                        actual_data[key] = 'standard'
                                    elif key == 'aperture_preference':
                                        actual_data[key] = 'medium_dof'
                                else:
                                    # 如果不是字典，直接使用值
                                    actual_data[key] = prop
                        
                        # 验证是否有足够的数据
                        if len(actual_data) >= 5:
                            selection = CameraRigSelection(**actual_data)
                            logger.info("成功从 schema 中提取数据")
                        else:
                            # 数据不足，使用默认值
                            logger.warning("从 schema 提取的数据不足，使用默认配置")
                            selection = CameraRigSelection(
                                rig_type='hollywood_cinema',
                                reasoning='Default selection - LLM returned schema instead of data',
                                confidence=0.7,
                                focal_length_preference='standard',
                                aperture_preference='medium_dof'
                            )
                    else:
                        # 正常的数据格式，直接解析
                        selection = CameraRigSelection(**selection_dict)
                        
                except json.JSONDecodeError as json_err:
                    logger.error(f"JSON 解析失败: {json_err}")
                    # 使用默认配置
                    logger.warning("使用默认器材配置")
                    selection = CameraRigSelection(
                        rig_type='hollywood_cinema',
                        reasoning='Default selection - JSON parsing failed',
                        confidence=0.6,
                        focal_length_preference='standard',
                        aperture_preference='medium_dof'
                    )
            else:
                # 没有找到 JSON，使用默认配置
                logger.warning("未找到有效 JSON，使用默认器材配置")
                selection = CameraRigSelection(
                    rig_type='hollywood_cinema',
                    reasoning='Default selection - no valid JSON found',
                    confidence=0.6,
                    focal_length_preference='standard',
                    aperture_preference='medium_dof'
                )
        
        return selection
    
    def _build_rigs_description(self) -> str:
        """构建器材描述文本"""
        descriptions = []
        
        for rig_type, rig_data in self.rigs.items():
            desc = f"""
{rig_type.upper()}:
- Name: {rig_data['name']}
- Camera: {rig_data['camera']}
- Lens: {', '.join(rig_data['lens'])}
- Aspect Ratio: {rig_data['aspect_ratio']}
- Description: {rig_data['description']}
- Best for: {', '.join(rig_data['use_cases'])}
"""
            if 'film_stock' in rig_data:
                desc += f"- Film Stock: {rig_data['film_stock']}\n"
            if 'shutter' in rig_data:
                desc += f"- Shutter: {rig_data['shutter']}\n"
            if 'texture' in rig_data:
                desc += f"- Texture: {', '.join(rig_data['texture'])}\n"
            
            descriptions.append(desc)
        
        return "\n".join(descriptions)
    
    def _build_rig_config_from_selection(
        self, 
        selection: CameraRigSelection, 
        script: Script
    ) -> CameraRigConfig:
        """
        根据选择结果构建完整的器材配置
        
        Args:
            selection: 大模型选择结果
            script: 剧本对象
            
        Returns:
            CameraRigConfig: 器材配置
        """
        # 验证器材类型
        if selection.rig_type not in self.rigs:
            logger.warning(f"未知的器材类型: {selection.rig_type}，使用默认")
            selection.rig_type = 'hollywood_cinema'
        
        rig_data = self.rigs[selection.rig_type]
        
        # 获取焦距和光圈
        focal_length = self._get_focal_length(selection.focal_length_preference)
        aperture = self._get_aperture(selection.aperture_preference)
        
        config = CameraRigConfig(
            rig_type=selection.rig_type,
            name=rig_data['name'],
            camera=rig_data['camera'],
            lens=rig_data['lens'],
            film_stock=rig_data.get('film_stock'),
            shutter=rig_data.get('shutter'),
            texture=rig_data.get('texture'),
            aspect_ratio=rig_data['aspect_ratio'],
            description=rig_data['description'],
            focal_length=focal_length,
            aperture=aperture
        )
        
        return config
    
    def _get_focal_length(self, preference: str) -> str:
        """获取焦距范围"""
        focal_lengths = self.optical_params['focal_lengths']
        if preference in focal_lengths:
            return focal_lengths[preference]['range']
        return focal_lengths['standard']['range']
    
    def _get_aperture(self, preference: str) -> str:
        """获取光圈范围"""
        apertures = self.optical_params['aperture']
        if preference in apertures:
            return apertures[preference]['range']
        return apertures['medium_dof']['range']
    
    def _select_with_keywords(self, script: Script) -> CameraRigConfig:
        """
        使用关键词匹配选择器材（备用方案）
        
        Args:
            script: 剧本对象
            
        Returns:
            CameraRigConfig: 器材配置
        """
        # 分析剧本风格和内容
        analysis = self._analyze_script_style(script)
        
        # 根据分析结果选择器材
        rig_type = self._match_rig_type(analysis)
        
        # 构建完整配置
        rig_config = self._build_rig_config(rig_type, script)
        
        return rig_config
    
    def _analyze_script_style(self, script: Script) -> Dict[str, Any]:
        """
        分析剧本风格（关键词匹配）
        
        Args:
            script: 剧本对象
            
        Returns:
            Dict: 分析结果
        """
        theme = script.theme.lower()
        style = script.style.lower() if hasattr(script, 'style') and script.style else ""
        
        # 关键词匹配
        keywords = {
            'hollywood_cinema': ['电影', '史诗', '剧情', '大片', 'cinematic', 'epic', 'drama'],
            'indie_vintage': ['复古', '怀旧', '艺术', '独立', 'vintage', 'retro', 'indie', 'artistic'],
            'action_sport': ['动作', '运动', '快速', '激烈', 'action', 'sport', 'fast', 'dynamic'],
            'lofi_retro': ['低保真', 'vhs', '实验', '故障', 'lofi', 'glitch', 'experimental']
        }
        
        scores = {}
        for rig_type, words in keywords.items():
            score = 0
            for word in words:
                if word in theme or word in style:
                    score += 1
            scores[rig_type] = score
        
        # 分析镜头类型
        shot_types = [shot.shot_type for shot in script.scenes if hasattr(shot, 'shot_type')]
        camera_movements = [shot.camera_movement for shot in script.scenes if hasattr(shot, 'camera_movement')]
        
        return {
            'scores': scores,
            'theme': theme,
            'style': style,
            'shot_types': shot_types,
            'camera_movements': camera_movements
        }
    
    def _match_rig_type(self, analysis: Dict[str, Any]) -> str:
        """
        匹配器材类型
        
        Args:
            analysis: 分析结果
            
        Returns:
            str: 器材类型
        """
        scores = analysis['scores']
        
        # 如果有明确的高分匹配，使用它
        max_score = max(scores.values())
        if max_score > 0:
            for rig_type, score in scores.items():
                if score == max_score:
                    return rig_type
        
        # 默认使用 hollywood_cinema（最通用）
        return 'hollywood_cinema'
    
    def _build_rig_config(self, rig_type: str, script: Script) -> CameraRigConfig:
        """
        构建完整的器材配置
        
        Args:
            rig_type: 器材类型
            script: 剧本对象
            
        Returns:
            CameraRigConfig: 器材配置
        """
        rig_data = self.rigs[rig_type]
        
        # 选择焦距（根据镜头类型）
        focal_length = self._select_focal_length(script)
        
        # 选择光圈（根据场景需求）
        aperture = self._select_aperture(script)
        
        config = CameraRigConfig(
            rig_type=rig_type,
            name=rig_data['name'],
            camera=rig_data['camera'],
            lens=rig_data['lens'],
            film_stock=rig_data.get('film_stock'),
            shutter=rig_data.get('shutter'),
            texture=rig_data.get('texture'),
            aspect_ratio=rig_data['aspect_ratio'],
            description=rig_data['description'],
            focal_length=focal_length,
            aperture=aperture
        )
        
        return config
    
    def _select_focal_length(self, script: Script) -> str:
        """
        选择焦距
        
        Args:
            script: 剧本对象
            
        Returns:
            str: 焦距描述
        """
        # 统计镜头类型
        shot_types = [shot.shot_type.lower() if hasattr(shot, 'shot_type') else '' 
                     for shot in script.scenes]
        
        # 根据镜头类型选择焦距
        if any('wide' in st or 'establishing' in st for st in shot_types):
            return self.optical_params['focal_lengths']['wide']['range']
        elif any('close' in st or 'extreme close' in st for st in shot_types):
            return self.optical_params['focal_lengths']['portrait']['range']
        elif any('medium' in st for st in shot_types):
            return self.optical_params['focal_lengths']['standard']['range']
        else:
            return self.optical_params['focal_lengths']['standard']['range']
    
    def _select_aperture(self, script: Script) -> str:
        """
        选择光圈
        
        Args:
            script: 剧本对象
            
        Returns:
            str: 光圈描述
        """
        # 默认使用中等景深
        return self.optical_params['aperture']['medium_dof']['range']
    
    def _analyze_script_style(self, script: Script) -> Dict[str, Any]:
        """
        分析剧本风格
        
        Args:
            script: 剧本对象
            
        Returns:
            Dict: 分析结果
        """
        theme = script.theme.lower()
        style = script.style.lower() if hasattr(script, 'style') and script.style else ""
        
        # 关键词匹配
        keywords = {
            'hollywood_cinema': ['电影', '史诗', '剧情', '大片', 'cinematic', 'epic', 'drama'],
            'indie_vintage': ['复古', '怀旧', '艺术', '独立', 'vintage', 'retro', 'indie', 'artistic'],
            'action_sport': ['动作', '运动', '快速', '激烈', 'action', 'sport', 'fast', 'dynamic'],
            'lofi_retro': ['低保真', 'vhs', '实验', '故障', 'lofi', 'glitch', 'experimental']
        }
        
        scores = {}
        for rig_type, words in keywords.items():
            score = 0
            for word in words:
                if word in theme or word in style:
                    score += 1
            scores[rig_type] = score
        
        # 分析镜头类型
        shot_types = [shot.shot_type for shot in script.scenes if hasattr(shot, 'shot_type')]
        camera_movements = [shot.camera_movement for shot in script.scenes if hasattr(shot, 'camera_movement')]
        
        return {
            'scores': scores,
            'theme': theme,
            'style': style,
            'shot_types': shot_types,
            'camera_movements': camera_movements
        }
    
    def _match_rig_type(self, analysis: Dict[str, Any]) -> str:
        """
        匹配器材类型
        
        Args:
            analysis: 分析结果
            
        Returns:
            str: 器材类型
        """
        scores = analysis['scores']
        
        # 如果有明确的高分匹配，使用它
        max_score = max(scores.values())
        if max_score > 0:
            for rig_type, score in scores.items():
                if score == max_score:
                    return rig_type
        
        # 默认使用 hollywood_cinema（最通用）
        return 'hollywood_cinema'
    
    def _build_rig_config(self, rig_type: str, script: Script) -> CameraRigConfig:
        """
        构建完整的器材配置
        
        Args:
            rig_type: 器材类型
            script: 剧本对象
            
        Returns:
            CameraRigConfig: 器材配置
        """
        rig_data = self.rigs[rig_type]
        
        # 选择焦距（根据镜头类型）
        focal_length = self._select_focal_length(script)
        
        # 选择光圈（根据场景需求）
        aperture = self._select_aperture(script)
        
        config = CameraRigConfig(
            rig_type=rig_type,
            name=rig_data['name'],
            camera=rig_data['camera'],
            lens=rig_data['lens'],
            film_stock=rig_data.get('film_stock'),
            shutter=rig_data.get('shutter'),
            texture=rig_data.get('texture'),
            aspect_ratio=rig_data['aspect_ratio'],
            description=rig_data['description'],
            focal_length=focal_length,
            aperture=aperture
        )
        
        return config
    
    def _select_focal_length(self, script: Script) -> str:
        """
        选择焦距
        
        Args:
            script: 剧本对象
            
        Returns:
            str: 焦距描述
        """
        # 统计镜头类型
        shot_types = [shot.shot_type.lower() if hasattr(shot, 'shot_type') else '' 
                     for shot in script.scenes]
        
        # 根据镜头类型选择焦距
        if any('wide' in st or 'establishing' in st for st in shot_types):
            return self.optical_params['focal_lengths']['wide']['range']
        elif any('close' in st or 'extreme close' in st for st in shot_types):
            return self.optical_params['focal_lengths']['portrait']['range']
        elif any('medium' in st for st in shot_types):
            return self.optical_params['focal_lengths']['standard']['range']
        else:
            return self.optical_params['focal_lengths']['standard']['range']
    
    def _select_aperture(self, script: Script) -> str:
        """
        选择光圈
        
        Args:
            script: 剧本对象
            
        Returns:
            str: 光圈描述
        """
        # 默认使用中等景深
        return self.optical_params['aperture']['medium_dof']['range']
    
    def get_rig_prompt_text(self, rig_config: CameraRigConfig) -> str:
        """
        生成器材提示词文本
        
        Args:
            rig_config: 器材配置
            
        Returns:
            str: 提示词文本
        """
        prompt_parts = []
        
        # 摄影机
        prompt_parts.append(f"Shot with {rig_config.camera}")
        
        # 镜头
        if rig_config.lens:
            lens_text = " or ".join(rig_config.lens)
            prompt_parts.append(f"using {lens_text}")
        
        # 胶片
        if rig_config.film_stock:
            prompt_parts.append(f"{rig_config.film_stock} film stock")
        
        # 快门
        if rig_config.shutter:
            prompt_parts.append(f"{rig_config.shutter}")
        
        # 焦距
        if rig_config.focal_length:
            prompt_parts.append(f"focal length {rig_config.focal_length}")
        
        # 光圈
        if rig_config.aperture:
            prompt_parts.append(f"aperture {rig_config.aperture}")
        
        # 画幅
        prompt_parts.append(f"{rig_config.aspect_ratio} aspect ratio")
        
        # 质感
        if rig_config.texture:
            texture_text = ", ".join(rig_config.texture)
            prompt_parts.append(f"with {texture_text} texture")
        
        return ", ".join(prompt_parts)
    
    def get_available_rigs(self) -> Dict[str, Dict[str, Any]]:
        """
        获取所有可用的器材配置
        
        Returns:
            Dict: 器材配置字典
        """
        return self.rigs
    
    def select_rig_manually(self, rig_type: str) -> CameraRigConfig:
        """
        手动选择器材
        
        Args:
            rig_type: 器材类型
            
        Returns:
            CameraRigConfig: 器材配置
        """
        if rig_type not in self.rigs:
            raise ValueError(f"未知的器材类型: {rig_type}")
        
        rig_data = self.rigs[rig_type]
        
        config = CameraRigConfig(
            rig_type=rig_type,
            name=rig_data['name'],
            camera=rig_data['camera'],
            lens=rig_data['lens'],
            film_stock=rig_data.get('film_stock'),
            shutter=rig_data.get('shutter'),
            texture=rig_data.get('texture'),
            aspect_ratio=rig_data['aspect_ratio'],
            description=rig_data['description'],
            focal_length=self.optical_params['focal_lengths']['standard']['range'],
            aperture=self.optical_params['aperture']['medium_dof']['range']
        )
        
        return config
