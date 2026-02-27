"""
完整帧生成器模块 (v6.1)
直接生成包含主体+背景的完整首尾帧
"""
from .generator import CompleteFrameGenerator
from .frame_verifier import FrameVerifier
from .action_rewriter import ActionRewriter

__all__ = ['CompleteFrameGenerator', 'FrameVerifier', 'ActionRewriter']
