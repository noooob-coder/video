#!/usr/bin/env python3
"""
视频格式转换工具
"""
import cv2
import os

def convert_to_web_compatible(input_path, output_path):
    """转换视频为Web兼容格式"""
    
    # 读取原视频
    cap = cv2.VideoCapture(input_path)
    
    if not cap.isOpened():
        print(f"无法打开视频文件: {input_path}")
        return False
    
    # 获取视频属性
    fps = cap.get(cv2.CAP_PROP_FPS)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    
    print(f"原视频: {width}x{height}, {fps} FPS")
    
    # 设置输出编码器 (H.264, Web兼容)
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(output_path, fourcc, fps, (width, height))
    
    frame_count = 0
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        
        out.write(frame)
        frame_count += 1
        
        if frame_count % 100 == 0:
            print(f"已处理 {frame_count} 帧")
    
    cap.release()
    out.release()
    
    print(f"转换完成: {output_path}")
    print(f"总帧数: {frame_count}")
    
    return True

if __name__ == "__main__":
    input_file = "outputs/final_videos/20260109_153814_final_video.mp4"
    output_file = "outputs/final_videos/20260109_153814_final_video_web.mp4"
    
    if os.path.exists(input_file):
        convert_to_web_compatible(input_file, output_file)
    else:
        print(f"输入文件不存在: {input_file}")