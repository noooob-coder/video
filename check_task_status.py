"""检查veo任务状态"""
import sys
sys.path.insert(0, '.')

import httpx
import os
import time
from dotenv import load_dotenv

def check_task_status(task_id):
    """检查任务状态"""
    load_dotenv()
    
    base_url = "https://ai.t8star.cn"
    api_key = os.getenv("VEO_API_KEY")
    
    print(f"检查任务状态: {task_id}")
    print("=" * 60)
    
    headers = {"Authorization": f"Bearer {api_key}"}
    
    endpoints_to_try = [
        f"{base_url}/v2/videos/generations/{task_id}",
        f"{base_url}/v2/videos/{task_id}",
        f"{base_url}/v2/tasks/{task_id}",
    ]
    
    with httpx.Client(timeout=30.0) as client:
        for endpoint in endpoints_to_try:
            print(f"\n尝试端点: {endpoint}")
            try:
                response = client.get(endpoint, headers=headers)
                print(f"状态码: {response.status_code}")
                
                if response.status_code == 200:
                    result = response.json()
                    print(f"完整响应: {result}")
                    
                    status = result.get('status', '')
                    progress = result.get('progress', '0%')
                    
                    print(f"\n任务状态: {status}")
                    print(f"进度: {progress}")
                    
                    if status == 'SUCCESS':
                        video_url = result.get('data', {}).get('output')
                        if video_url:
                            print(f"✓ 视频完成！URL: {video_url}")
                            
                            # 尝试下载
                            print("开始下载视频...")
                            download_response = client.get(video_url)
                            if download_response.status_code == 200:
                                output_path = f"downloaded_video_{int(time.time())}.mp4"
                                with open(output_path, 'wb') as f:
                                    f.write(download_response.content)
                                print(f"✓ 视频已下载: {output_path}")
                                
                                # 检查文件大小
                                import os
                                size = os.path.getsize(output_path)
                                print(f"✓ 文件大小: {size:,} bytes ({size/1024/1024:.2f} MB)")
                            else:
                                print(f"✗ 下载失败: {download_response.status_code}")
                        else:
                            print("✗ 任务完成但没有视频URL")
                    elif status in ['failed', 'error', 'FAILED']:
                        print(f"✗ 任务失败: {result.get('fail_reason', 'Unknown error')}")
                    else:
                        print(f"任务进行中...")
                    
                    return result
                    
                elif response.status_code == 404:
                    print("404 - 任务不存在或端点错误")
                else:
                    print(f"错误响应: {response.text[:200]}...")
                    
            except Exception as e:
                print(f"请求失败: {e}")
    
    return None

if __name__ == "__main__":
    # 使用最新的任务ID
    task_id = "video_9aa93fca-1529-4fd0-bb39-4411ae599bc9"
    check_task_status(task_id)