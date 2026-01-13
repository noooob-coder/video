#!/usr/bin/env python3
"""
检查视频文件信息
"""
import os
from pathlib import Path

def check_video_file():
    video_path = "outputs/final_videos/20260109_153814_final_video.mp4"
    
    if not os.path.exists(video_path):
        print(f"视频文件不存在: {video_path}")
        return
    
    # 基本文件信息
    file_size = os.path.getsize(video_path)
    print(f"视频文件: {video_path}")
    print(f"文件大小: {file_size / (1024*1024):.2f} MB")
    
    # 尝试读取文件头
    try:
        with open(video_path, 'rb') as f:
            header = f.read(32)
            print(f"文件头 (hex): {header.hex()}")
            print(f"文件头 (ascii): {header}")
            
            # 检查是否是有效的MP4文件
            if b'ftyp' in header:
                print("✓ 检测到MP4文件头")
            else:
                print("✗ 未检测到有效的MP4文件头")
                
    except Exception as e:
        print(f"读取文件失败: {e}")
    
    # 尝试使用OpenCV检查视频
    try:
        import cv2
        cap = cv2.VideoCapture(video_path)
        
        if cap.isOpened():
            frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            fps = cap.get(cv2.CAP_PROP_FPS)
            width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            duration = frame_count / fps if fps > 0 else 0
            
            print(f"✓ OpenCV可以读取视频:")
            print(f"  分辨率: {width}x{height}")
            print(f"  帧数: {frame_count}")
            print(f"  帧率: {fps:.2f} FPS")
            print(f"  时长: {duration:.2f} 秒")
            
            # 尝试读取第一帧
            ret, frame = cap.read()
            if ret:
                print("✓ 可以读取视频帧")
            else:
                print("✗ 无法读取视频帧")
                
        else:
            print("✗ OpenCV无法打开视频文件")
            
        cap.release()
        
    except ImportError:
        print("OpenCV未安装，跳过视频检查")
    except Exception as e:
        print(f"OpenCV检查失败: {e}")

if __name__ == "__main__":
    check_video_file()