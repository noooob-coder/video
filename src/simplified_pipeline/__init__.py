"""
简化版流水线模块
"""
from .pipeline import (
    SimplifiedPipeline,
    SimplifiedPipelineConfig,
    generate_video_from_theme_simplified,
    generate_video_from_script_simplified
)

__all__ = [
    'SimplifiedPipeline',
    'SimplifiedPipelineConfig',
    'generate_video_from_theme_simplified',
    'generate_video_from_script_simplified'
]
