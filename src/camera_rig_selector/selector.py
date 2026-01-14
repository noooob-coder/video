"""
摄影器材选择器
根据剧本内容智能选择合适的虚拟摄影器材配置
"""
from typing import Optional, Dict, Any, List
import yaml
from pathlib import Path
from pydantic import BaseModel
import logging

from ..models import Script

logger = logging.getLogger(__name__)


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
    """摄影器材选择器"""
    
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
        
        print("  ✓ 摄影器材选择器初始化完成")
    
    def select_rig_for_script(self, script: Script) -> CameraRigConfig:
        """
        根据剧本智能选择摄影器材
        
        Args:
            script: 剧本对象
            
        Returns:
            CameraRigConfig: 选择的器材配置
        """
        print("\n🎥 开始选择摄影器材...")
        
        # 分析剧本风格和内容
        analysis = self._analyze_script_style(script)
        
        # 根据分析结果选择器材
        rig_type = self._match_rig_type(analysis)
        
        # 构建完整配置
        rig_config = self._build_rig_config(rig_type, script)
        
        print(f"   ✓ 选择器材: {rig_config.name}")
        print(f"   📷 摄影机: {rig_config.camera}")
        print(f"   🔍 镜头: {', '.join(rig_config.lens)}")
        print(f"   📐 画幅: {rig_config.aspect_ratio}")
        
        return rig_config
    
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
