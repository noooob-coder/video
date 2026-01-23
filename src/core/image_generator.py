"""
图像生成API客户端
使用 OpenAI 兼容的 API 接口调用图像生成模型
支持 nano-banana-2-4k, dall-e-3 等模型
"""
import os
import base64
import httpx
import time
from pathlib import Path
from typing import Optional, List
from PIL import Image
from io import BytesIO
import yaml
from dotenv import load_dotenv
from openai import OpenAI


class ImageGenerator:
    """图像生成器 - 调用图像生成 API"""
    
    def __init__(self, config_path: Optional[str] = None):
        load_dotenv()
        
        if config_path is None:
            config_path = Path(__file__).parent.parent.parent / "config" / "config.yaml"
        
        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = yaml.safe_load(f)
        
        self.image_config = self.config['image_generation']
        self.base_url = self.image_config.get('base_url', 'https://ai.t8star.cn/v1')
        self.api_key = os.getenv(self.image_config.get('api_key_env', 'NANOBANANA_API_KEY'))
        self.model = self.image_config.get('model', 'nano-banana-2-4k')
        self.image_size = self.image_config.get('image_size', [1024, 1024])
        self.quality = self.image_config.get('quality', 'hd')
        self.timeout = self.image_config.get('timeout', 300)  # 默认5分钟
        
        if not self.api_key:
            raise ValueError(f"API key not found. Please set {self.image_config.get('api_key_env')} environment variable.")
        
        # 使用 OpenAI SDK，设置较长超时
        self.client = OpenAI(
            api_key=self.api_key,
            base_url=self.base_url,
            timeout=self.timeout
        )
    
    def generate(
        self, 
        prompt: str, 
        output_path: Optional[str] = None,
        size: Optional[str] = None,
        n: int = 1
    ) -> List[Image.Image]:
        """
        生成图像
        
        Args:
            prompt: 图像描述提示词
            output_path: 可选的保存路径
            size: 图像尺寸 (如 "1024x1024")
            n: 生成数量
            
        Returns:
            PIL Image 列表
        """
        if size is None:
            size = f"{self.image_size[0]}x{self.image_size[1]}"
        
        print(f"    调用 {self.model} 生成图像...")
        
        try:
            # 使用 OpenAI SDK 生成图像
            response = self.client.images.generate(
                model=self.model,
                prompt=prompt,
                n=n,
                size=size
            )
            
            images = []
            for i, img_data in enumerate(response.data):
                image = None
                
                # 优先使用 URL
                if img_data.url:
                    print(f"    下载图像从 URL...")
                    image = self._download_image(img_data.url)
                # 其次使用 base64
                elif img_data.b64_json:
                    print(f"    解码 base64 图像...")
                    image_bytes = base64.b64decode(img_data.b64_json)
                    image = Image.open(BytesIO(image_bytes))
                
                if image:
                    images.append(image)
                    
                    # 保存图像
                    if output_path:
                        if n > 1:
                            path = Path(output_path)
                            save_path = path.parent / f"{path.stem}_{i}{path.suffix}"
                        else:
                            save_path = Path(output_path)
                        save_path.parent.mkdir(parents=True, exist_ok=True)
                        image.save(save_path)
                        print(f"    ✓ 图像已保存: {save_path}")
            
            return images
            
        except Exception as e:
            print(f"    ✗ 图像生成失败: {e}")
            raise
    
    def _download_image(self, url: str) -> Image.Image:
        """从 URL 下载图像"""
        with httpx.Client(timeout=60.0) as client:
            response = client.get(url)
            response.raise_for_status()
            return Image.open(BytesIO(response.content))
    
    def generate_with_reference(
        self,
        prompt: str,
        reference_image_path: str,
        output_path: Optional[str] = None,
        strength: float = 0.7,
        n: int = 1,
        max_retries: int = 3,
        retry_delay: float = 2.0
    ) -> List[Image.Image]:
        """
        基于参考图像生成新图像 (图生图)
        使用专门的 /v1/images/edits 端点
        
        Args:
            prompt: 图像描述
            reference_image_path: 参考图像路径
            output_path: 输出路径
            strength: 变化强度 (0-1)
            n: 生成数量
            max_retries: 最大重试次数
            retry_delay: 重试延迟（秒）
            
        Returns:
            PIL Image 列表
        """
        print(f"    使用 {self.model} 进行图生图（生成{n}张）...")
        
        last_error = None
        for attempt in range(max_retries):
            try:
                # 读取参考图像
                with open(reference_image_path, 'rb') as f:
                    image_data = f.read()
                
                # 构建图生图专用的URL
                # 从 https://ai.t8star.cn/v1 变为 https://ai.t8star.cn/v1/images/edits
                if self.base_url.endswith('/v1'):
                    edit_url = self.base_url + '/images/edits'
                else:
                    # 如果base_url不是以/v1结尾，需要处理
                    edit_url = self.base_url.rstrip('/') + '/v1/images/edits'
                
                if attempt > 0:
                    print(f"    🔄 重试 {attempt}/{max_retries-1}...")
                
                print(f"    图生图URL: {edit_url}")
                
                # 构建请求
                files = {
                    'image': ('reference.png', image_data, 'image/png')
                }
                
                data = {
                    'prompt': prompt,
                    'model': self.model,
                    'size': f"{self.image_size[0]}x{self.image_size[1]}",
                    'n': n  # 👈 支持批量生成
                }
                
                headers = {
                    'Authorization': f'Bearer {self.api_key}'
                }
                
                # 发送请求
                with httpx.Client(timeout=self.timeout) as client:
                    response = client.post(edit_url, files=files, data=data, headers=headers)
                    response.raise_for_status()
                    
                    result = response.json()
                    
                    # 处理响应
                    if 'data' in result and len(result['data']) > 0:
                        images = []
                        
                        for i, img_data in enumerate(result['data']):
                            # 优先使用 URL
                            if 'url' in img_data and img_data['url']:
                                print(f"    下载图生图结果 {i+1}/{n}...")
                                image = self._download_image(img_data['url'])
                            # 其次使用 base64
                            elif 'b64_json' in img_data and img_data['b64_json']:
                                print(f"    解码图生图 base64 {i+1}/{n}...")
                                image_bytes = base64.b64decode(img_data['b64_json'])
                                image = Image.open(BytesIO(image_bytes))
                            else:
                                raise ValueError(f"响应中第{i+1}张图像没有找到图像数据")
                            
                            images.append(image)
                            
                            # 保存图像
                            if output_path:
                                if n > 1:
                                    path = Path(output_path)
                                    save_path = path.parent / f"{path.stem}_{i+1}{path.suffix}"
                                else:
                                    save_path = Path(output_path)
                                save_path.parent.mkdir(parents=True, exist_ok=True)
                                image.save(save_path)
                                print(f"    ✓ 图生图结果已保存: {save_path}")
                        
                        return images
                    else:
                        raise ValueError("API响应格式错误")
                        
            except (httpx.HTTPStatusError, httpx.RequestError, ValueError) as e:
                last_error = e
                if attempt < max_retries - 1:
                    print(f"    ⚠️ 图生图失败: {e}")
                    print(f"    ⏳ 等待 {retry_delay} 秒后重试...")
                    time.sleep(retry_delay)
                    # 指数退避：每次重试延迟翻倍
                    retry_delay *= 2
                else:
                    print(f"    ❌ 图生图失败: {e}")
                    raise

    def generate_with_multiple_references(
        self,
        prompt: str,
        reference_image_paths: List[str],
        output_path: Optional[str] = None,
        strength: float = 0.7,
        n: int = 1,
        max_retries: int = 3,
        retry_delay: float = 2.0
    ) -> List[Image.Image]:
        """
        基于多张参考图像生成新图像 (多图生图)
        支持同时输入情绪板和三视图等多个参考
        
        Args:
            prompt: 图像描述
            reference_image_paths: 参考图像路径列表
            output_path: 输出路径
            strength: 变化强度 (0-1)
            n: 生成数量
            max_retries: 最大重试次数
            retry_delay: 重试延迟（秒）
            
        Returns:
            PIL Image 列表
        """
        print(f"    使用 {self.model} 进行多图生图（{len(reference_image_paths)}张参考图，生成{n}张）...")
        
        last_error = None
        for attempt in range(max_retries):
            try:
                # 构建图生图专用的URL
                if self.base_url.endswith('/v1'):
                    edit_url = self.base_url + '/images/edits'
                else:
                    edit_url = self.base_url.rstrip('/') + '/v1/images/edits'
                
                if attempt > 0:
                    print(f"    🔄 重试 {attempt}/{max_retries-1}...")
                
                print(f"    多图生图URL: {edit_url}")
                
                # 读取所有参考图像并构建files列表
                files = []
                for i, image_path in enumerate(reference_image_paths):
                    if not Path(image_path).exists():
                        print(f"    ⚠️ 参考图片 {image_path} 不存在，跳过")
                        continue
                        
                    with open(image_path, 'rb') as f:
                        image_data = f.read()
                    
                    # 使用多个image字段（测试证明这种方式有效）
                    files.append(('image', (f'reference_{i}.png', image_data, 'image/png')))
                    print(f"    📸 添加参考图片 {i+1}: {Path(image_path).name}")
                
                if not files:
                    raise ValueError("没有有效的参考图片")
                
                data = {
                    'prompt': prompt,
                    'model': self.model,
                    'size': f"{self.image_size[0]}x{self.image_size[1]}",
                    'n': n  # 👈 支持批量生成
                }
                
                headers = {
                    'Authorization': f'Bearer {self.api_key}'
                }
                
                # 发送请求
                with httpx.Client(timeout=self.timeout) as client:
                    response = client.post(edit_url, files=files, data=data, headers=headers)
                    response.raise_for_status()
                    
                    result = response.json()
                    
                    # 处理响应
                    if 'data' in result and len(result['data']) > 0:
                        images = []
                        
                        for i, img_data in enumerate(result['data']):
                            # 优先使用 URL
                            if 'url' in img_data and img_data['url']:
                                print(f"    下载多图生图结果 {i+1}/{n}...")
                                image = self._download_image(img_data['url'])
                            # 其次使用 base64
                            elif 'b64_json' in img_data and img_data['b64_json']:
                                print(f"    解码多图生图 base64 {i+1}/{n}...")
                                image_bytes = base64.b64decode(img_data['b64_json'])
                                image = Image.open(BytesIO(image_bytes))
                            else:
                                raise ValueError(f"响应中第{i+1}张图像没有找到图像数据")
                            
                            images.append(image)
                            
                            # 保存图像
                            if output_path:
                                if n > 1:
                                    path = Path(output_path)
                                    save_path = path.parent / f"{path.stem}_{i+1}{path.suffix}"
                                else:
                                    save_path = Path(output_path)
                                save_path.parent.mkdir(parents=True, exist_ok=True)
                                image.save(save_path)
                                print(f"    ✓ 多图生图结果已保存: {save_path}")
                        
                        return images
                    else:
                        raise ValueError("API响应格式错误")
                        
            except (httpx.HTTPStatusError, httpx.RequestError, ValueError) as e:
                last_error = e
                if attempt < max_retries - 1:
                    print(f"    ⚠️ 多图生图失败: {e}")
                    print(f"    ⏳ 等待 {retry_delay} 秒后重试...")
                    time.sleep(retry_delay)
                    # 指数退避：每次重试延迟翻倍
                    retry_delay *= 2
                else:
                    print(f"    ❌ 多图生图失败: {e}")
                    raise
