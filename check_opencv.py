#!/usr/bin/env python3
"""
检查OpenCV是否可用
"""

try:
    import cv2
    print('✅ OpenCV 可用，版本:', cv2.__version__)
    HAS_OPENCV = True
except ImportError:
    print('❌ OpenCV 未安装')
    HAS_OPENCV = False

print(f'HAS_OPENCV = {HAS_OPENCV}')