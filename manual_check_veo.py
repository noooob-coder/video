"""手动检查veo任务状态"""
import sys
sys.path.insert(0, '.')

import httpx
import os
import time
from dotenv import load_dotenv

def manual_check_task(task_id):
    """手动检查特定任务状态"""
    load_dotenv()
    
    base_url = "https://ai.t8star.cn/v1"
    api_key = os.getenv("VEO_API_KEY")
    
    print(f"检查任务: {task_id}")
    print("=" * 60)
    
    endpoints_to_try = [
        f"{base_url}/video/generations/{task_id}",
        f"{base_url}/videos/{task_id}",
        f"{base_url}/tasks/{task_id}",
        f"{base_url}/v1/video/generations/{task_id}",
    ]
    
    headers = {"Authorization": f"Bearer {api_key}"}
    
    with httpx.Client(timeout=30.0) as client:
        for endpoint in endpoints_to_try:
            print(f"\n尝试端点: {endpoint}")
            try:
                response = client.get(endpoint, headers=headers)
                print(f"状态码: {response.status_code}")
                
                if response.status_code == 200:
                    result = response.json()
                    print(f"响应: {result}")
                    
                    status = result.get('status', '')
                    if status in ['completed', 'succeeded', 'success', 'finished']:
                        video_url = (
                            result.get('video_url') or 
                            result.get('url') or 
                            result.get('output', {}).get('video_url') or
                            result.get('data', {}).get('url')
                        )
                        if video_url:
                            print(f"✓ 视频已完成！URL: {video_url}")
                            
                            # 尝试下载
                            download_response = client.get(video_url)
                            if download_response.status_code == 200:
                                output_path = f"manual_download_{int(time.time())}.mp4"
                                with open(output_path, 'wb') as f:
                                    f.write(download_response.content)
                                print(f"✓ 视频已下载: {output_path}")
                            else:
                                print(f"✗ 下载失败: {download_response.status_code}")
                        else:
                            print("✗ 任务完成但没有视频URL")
                    else:
                        print(f"任务状态: {status}")
                        
                elif response.status_code == 404:
                    print("404 - 任务不存在或端点错误")
                else:
                    print(f"错误响应: {response.text[:200]}...")
                    
            except Exception as e:
                print(f"请求失败: {e}")

if __name__ == "__main__":
    # 使用之前的任务ID
    task_id = "veo3.1:1767857466-uNIKeo2Gxh"
    manual_check_task(task_id)