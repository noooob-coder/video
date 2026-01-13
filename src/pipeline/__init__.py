"""
主流程编排模块 - 新工作流
"""
from ..new_pipeline import (
    NewPipeline, 
    NewPipelineConfig,
    generate_video_from_theme_new,
    generate_video_from_script_new
)

__all__ = [
    'NewPipeline',
    'NewPipelineConfig', 
    'generate_video_from_theme_new',
    'generate_video_from_script_new'
]
