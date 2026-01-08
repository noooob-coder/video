"""
视频生成API客户端
使用 veo 3.1 模型进行图生视频
根据第三方API文档重写
"""
import os
import base64
import httpx
import time
from pathlib import Path
from typing import Optional, Tuple
import yaml
from dotenv import load_dotenv


class VideoGeneratorAPI:
    """视频生成器 - 调用 veo 3.1 API"""
    
    def __init__(self, config_path: Optional[str] = None):
        load_dotenv()
        
        if config_path is None:
            config_path = Path(__file__).parent.parent.parent / "config" / "config.yaml"
        
        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = yaml.safe_load(f)
        
        self.video_config = self.config['video_generation']
        self.base_url = self.video_config.get('base_url', 'https://ai.t8star.cn')
        self.api_key = os.getenv(self.video_config.get('api_key_env', 'VEO_API_KEY'))
        self.model = self.video_config.get('model', 'veo3.1')
        self.duration = self.video_config.get('duration_between_keyframes', 5)
        self.fps = self.video_config.get('fps', 24)
        self.timeout = self.video_config.get('timeout', 900)
        
        # 连接和读取超时
        self.connect_timeout = 60.0
        self.read_timeout = 300.0
        
        if not self.api_key:
            raise ValueError(f"API key not found. Please set {self.video_config.get('api_key_env')} environment variable.")
    
    def generate_transition(
        self,
        from_image_path: str,
        to_image_path: str,
        prompt: str,
        output_path: str,
        duration: Optional[int] = None
    ) -> str:
        """
        生成两个关键帧之间的过渡视频
        
        Args:
            from_image_path: 起始关键帧图像路径
            to_image_path: 结束关键帧图像路径 (当前API可能不支持双图)
            prompt: 运镜/过渡描述提示词
            output_path: 输出视频路径
            duration: 视频时长(秒)
            
        Returns:
            生成的视频文件路径
        """
        # 使用起始图像生成视频
        return self.generate_from_image(from_image_path, prompt, output_path, duration)
    
    def generate_from_image(
        self,
        image_path: str,
        prompt: str,
        output_path: str,
        duration: Optional[int] = None
    ) -> str:
        """
        从单张图像生成视频
        
        Args:
            image_path: 输入图像路径
            prompt: 动作/运镜描述
            output_path: 输出视频路径
            duration: 视频时长(秒)
            
        Returns:
            生成的视频文件路径
        """
        if duration is None:
            duration = self.duration
        
        # 读取图像并转换为base64
        with open(image_path, 'rb') as f:
            image_bytes = f.read()
            image_base64 = base64.b64encode(image_bytes).decode('utf-8')
        
        print(f"    调用 {self.model} 生成视频...")
        print(f"    请求URL: {self.base_url}/v2/videos/generations")
        
        # 根据API文档构建请求
        payload = {
            "prompt": prompt,
            "model": self.model,
            "enhance_prompt": False,  # 不优化提示词
            "images": [f"data:image/png;base64,{image_base64}"],
            "aspect_ratio": "16:9"
        }
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        print(f"    请求payload大小: {len(str(payload))} 字符")
        
        # 发送请求，带重试机制
        max_retries = 3
        for attempt in range(max_retries):
            try:
                print(f"    尝试 {attempt + 1}/{max_retries}...")
                with httpx.Client(
                    timeout=httpx.Timeout(
                        connect=self.connect_timeout,
                        read=self.read_timeout,
                        write=60.0,
                        pool=60.0
                    )
                ) as client:
                    response = client.post(
                        f"{self.base_url}/v2/videos/generations",  # 正确的端点
                        headers=headers,
                        json=payload
                    )
                    print(f"    响应状态码: {response.status_code}")
                    response.raise_for_status()
                    result = response.json()
                    print(f"    响应内容: {result}")
                    break  # 成功则跳出重试循环
                    
            except (httpx.TimeoutException, httpx.ConnectError) as e:
                print(f"    尝试 {attempt + 1}/{max_retries} 失败: {e}")
                if attempt == max_retries - 1:
                    raise e
                time.sleep(5)  # 等待5秒后重试
        
        # 检查响应
        task_id = result.get('task_id')
        if not task_id:
            raise ValueError(f"API返回格式错误，未找到task_id: {result}")
        
        print(f"    任务已提交: {task_id}")
        
        # 轮询任务状态并下载
        return self._poll_and_download(task_id, output_path)
    
    def _poll_and_download(
        self, 
        task_id: str, 
        output_path: str,
        max_wait: int = 900,  # 15分钟
        poll_interval: int = 15  # 15秒轮询一次
    ) -> str:
        """轮询任务状态并下载结果"""
        start_time = time.time()
        
        headers = {"Authorization": f"Bearer {self.api_key}"}
        
        with httpx.Client(timeout=60.0) as client:
            while time.time() - start_time < max_wait:
                # 根据API文档，查询任务状态的端点可能是
                endpoints_to_try = [
                    f"{self.base_url}/v2/videos/generations/{task_id}",
                    f"{self.base_url}/v2/videos/{task_id}",
                    f"{self.base_url}/v2/tasks/{task_id}",
                ]
                
                result = None
                for endpoint in endpoints_to_try:
                    try:
                        response = client.get(endpoint, headers=headers)
                        if response.status_code == 200:
                            result = response.json()
                            break
                        elif response.status_code == 404:
                            continue  # 尝试下一个端点
                    except Exception as e:
                        continue
                
                if result is None:
                    print(f"    等待任务完成... ({int(time.time() - start_time)}s)")
                    time.sleep(poll_interval)
                    continue
                
                status = result.get('status', '').lower()
                progress = result.get('progress', 0)
                
                print(f"    视频生成中... 状态: {status}, 进度: {progress}%")
                
                if status in ['completed', 'succeeded', 'success', 'finished'] or status == 'SUCCESS':
                    # 查找视频URL - 根据实际响应格式
                    video_url = (
                        result.get('video_url') or 
                        result.get('url') or 
                        result.get('output', {}).get('video_url') or
                        result.get('data', {}).get('url') or
                        result.get('data', {}).get('output') or  # 新增：实际的URL位置
                        result.get('result', {}).get('url')
                    )
                    
                    if video_url:
                        return self._download_video(video_url, output_path)
                    else:
                        print(f"    视频完成但未找到URL，完整响应: {result}")
                        raise ValueError(f"Video completed but no URL found: {result}")
                
                elif status in ['failed', 'error']:
                    error_msg = result.get('error', result.get('message', 'Unknown error'))
                    raise ValueError(f"Video generation failed: {error_msg}")
                
                time.sleep(poll_interval)
        
        raise TimeoutError(f"Video generation timed out after {max_wait} seconds")
    
    def _download_video(self, url: str, output_path: str) -> str:
        """下载视频文件"""
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        
        print(f"    下载视频: {url[:50]}...")
        
        with httpx.Client(timeout=120.0) as client:
            response = client.get(url)
            response.raise_for_status()
            
            with open(output_path, 'wb') as f:
                f.write(response.content)
        
        print(f"    ✓ 视频已保存: {output_path}")
        return output_path