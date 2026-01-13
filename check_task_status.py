#!/usr/bin/env python3
"""
检查任务状态脚本
"""
import sys
import os
sys.path.append('.')

# 检查最终视频文件
final_videos_dir = "outputs/final_videos"
if os.path.exists(final_videos_dir):
    files = os.listdir(final_videos_dir)
    print(f"最终视频目录中的文件: {files}")
    
    # 找到最新的视频文件
    video_files = [f for f in files if f.endswith('.mp4')]
    if video_files:
        latest_video = max(video_files)
        video_path = os.path.join(final_videos_dir, latest_video)
        file_size = os.path.getsize(video_path)
        print(f"最新视频: {latest_video}")
        print(f"文件大小: {file_size / (1024*1024):.1f} MB")
        print(f"完整路径: {os.path.abspath(video_path)}")
    else:
        print("没有找到视频文件")
else:
    print("最终视频目录不存在")

# 检查web服务器是否在运行
try:
    import requests
    response = requests.get("http://localhost:8000/api/tasks", timeout=5)
    print(f"Web服务器状态: {response.status_code}")
    if response.status_code == 200:
        tasks = response.json()
        print(f"任务数量: {len(tasks)}")
        if tasks:
            latest_task = tasks[-1]  # 假设最后一个是最新的
            print(f"最新任务状态: {latest_task.get('status', 'unknown')}")
            print(f"最新任务进度: {latest_task.get('progress', 0)}%")
except Exception as e:
    print(f"无法连接到web服务器: {e}")