"""
英雄帧流水线模块
直接生成英雄帧，无需九宫格中间步骤
"""
from .pipeline import (
    HeroFramePipeline, 
    HeroFramePipelineConfig,
    generate_video_with_hero_frames,
    generate_video_from_script_with_hero_frames
)

__all__ = [
    'HeroFramePipeline', 
    'HeroFramePipelineConfig',
    'generate_video_with_hero_frames',
    'generate_video_from_script_with_hero_frames'
]
