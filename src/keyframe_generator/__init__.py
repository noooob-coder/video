"""
关键帧生成模块 (Step 3)
"""

def __getattr__(name):
    if name == 'KeyframeGenerator':
        from .generator import KeyframeGenerator
        return KeyframeGenerator
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

__all__ = ['KeyframeGenerator']
