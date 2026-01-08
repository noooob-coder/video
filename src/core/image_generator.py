"""
图像生成API客户端
使用 OpenAI 兼容的 API 接口调用图像生成模型
支持 nano-banana-2, dall-e-3 等模型
"""
import os
import base64
import httpx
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
        self.model = self.image_config.get('model', 'nano-banana-2')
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
        strength: float = 0.7
    ) -> Image.Image:
        """
        基于参考图像生成新图像 (图生图)
        注意: 不是所有模型都支持此功能
        
        Args:
            prompt: 图像描述
            reference_image_path: 参考图像路径
            output_path: 输出路径
            strength: 变化强度 (0-1)
            
        Returns:
            PIL Image
        """
        # 对于不支持图生图的模型，直接使用文生图
        print(f"    注意: 当前模型 {self.model} 使用文生图模式")
        images = self.generate(prompt, output_path)
        return images[0] if images else None
