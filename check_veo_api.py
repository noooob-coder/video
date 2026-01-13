"""
检查VEO API密钥和配置
"""
import os
from dotenv import load_dotenv
import httpx

load_dotenv()

def check_veo_api():
    """检查VEO API配置"""
    print("=" * 60)
    print("VEO API 配置检查")
    print("=" * 60)
    
    # 检查API密钥
    api_key = os.getenv('VEO_API_KEY')
    if not api_key:
        print("❌ VEO_API_KEY 未设置")
        print("   请在.env文件中设置: VEO_API_KEY=your_key_here")
        return False
    
    print(f"✓ API密钥已设置: {'*' * 10}{api_key[-8:]}")
    
    # 测试API连接
    base_url = "https://ai.t8star.cn"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    
    print(f"\n测试API连接: {base_url}")
    
    try:
        # 尝试一个简单的请求来验证token
        with httpx.Client(timeout=30.0) as client:
            # 注意：这里需要根据实际API文档调整测试端点
            # 如果API有健康检查或账户信息端点，使用那个
            print("   发送测试请求...")
            
            # 由于我们不知道具体的测试端点，这里只是示例
            # 实际使用时可能需要调整
            test_payload = {
                "prompt": "test",
                "model": "veo3.1",
                "images": ["data:image/jpeg;base64,/9j/4AAQSkZJRg=="],  # 最小的JPEG
                "aspect_ratio": "16:9",
                "duration": "5"
            }
            
            response = client.post(
                f"{base_url}/v2/videos/generations",
                headers=headers,
                json=test_payload
            )
            
            print(f"   响应状态码: {response.status_code}")
            
            if response.status_code == 200:
                result = response.json()
                print(f"   ✓ API连接成功")
                print(f"   任务ID: {result.get('task_id', 'N/A')}")
                return True
            elif response.status_code == 401:
                print(f"   ❌ 认证失败：API密钥无效或已过期")
                return False
            elif response.status_code == 403:
                print(f"   ❌ 权限不足：账户可能没有访问权限")
                return False
            elif response.status_code == 429:
                print(f"   ⚠️ 请求过于频繁：API配额可能已用完")
                return False
            else:
                print(f"   ⚠️ 未知响应: {response.text[:200]}")
                return False
                
    except httpx.TimeoutException:
        print(f"   ❌ 连接超时：无法连接到API服务器")
        return False
    except httpx.ConnectError as e:
        print(f"   ❌ 连接错误: {e}")
        return False
    except Exception as e:
        print(f"   ❌ 未知错误: {e}")
        return False

def check_image_size():
    """检查最近生成的图片大小"""
    print("\n" + "=" * 60)
    print("检查最近生成的图片大小")
    print("=" * 60)
    
    from pathlib import Path
    
    split_frames_dir = Path("outputs/keyframes/split_frames")
    if not split_frames_dir.exists():
        print("⚠️ 没有找到split_frames目录")
        return
    
    frames = sorted(split_frames_dir.glob("*.png"), key=lambda x: x.stat().st_mtime, reverse=True)
    
    if not frames:
        print("⚠️ 没有找到图片文件")
        return
    
    print(f"\n最近的5张图片:")
    for i, frame in enumerate(frames[:5]):
        size_mb = frame.stat().st_size / (1024 * 1024)
        print(f"  {i+1}. {frame.name}: {size_mb:.2f} MB")
        
        if size_mb > 5:
            print(f"     ⚠️ 图片过大！建议压缩")

if __name__ == "__main__":
    api_ok = check_veo_api()
    check_image_size()
    
    print("\n" + "=" * 60)
    if api_ok:
        print("✓ API配置正常")
    else:
        print("❌ API配置有问题，请检查：")
        print("  1. API密钥是否正确")
        print("  2. 账户是否有足够的配额")
        print("  3. 网络连接是否正常")
