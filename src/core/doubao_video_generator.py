"""
火山引擎豆包视频生成器
支持 doubao-seedance-1-5-pro-251215 模型进行图生视频
"""
import os
import base64
import time
from pathlib import Path
from typing import Optional
from PIL import Image
import io

# 火山引擎 SDK
from volcenginesdkarkruntime import Ark


class DoubaoVideoGenerator:
    """火山引擎豆包视频生成器"""

    def __init__(self, config: dict):
        """
        初始化豆包视频生成器

        Args:
            config: 视频生成配置字典
        """
        self.config = config
        self.base_url = config.get('base_url', 'https://ark.cn-beijing.volces.com/api/v3')
        self.api_key = os.getenv(config.get('api_key_env', 'ARK_API_KEY'))
        self.model = config.get('model', 'doubao-seedance-1-5-pro-251215')
        self.ratio = config.get('ratio', 'adaptive')
        self.duration = config.get('duration', 5)
        self.generate_audio = config.get('generate_audio', True)
        self.watermark = config.get('watermark', False)

        # 轮询配置
        polling_config = config.get('polling', {})
        self.poll_interval = polling_config.get('interval', 20)
        self.max_wait = polling_config.get('max_wait', 3600)

        if not self.api_key:
            raise ValueError(f"API key not found. Please set {config.get('api_key_env')} environment variable.")

        # 初始化 Ark 客户端
        self.client = Ark(
            base_url=self.base_url,
            api_key=self.api_key
        )

        print(f"  [OK] Doubao video generator initialized (model: {self.model})")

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
            duration: 视频时长(秒)，支持 5 或 10

        Returns:
            生成的视频文件路径
        """
        if duration is None:
            duration = self.duration

        # 读取并处理图像
        image_url = self._prepare_image(image_path)

        print(f"    调用 {self.model} 生成视频...")
        print(f"    提示词: {prompt[:100]}...")
        print(f"    时长: {duration}秒, 比例: {self.ratio}")

        # 构建请求内容
        content = [
            {
                "type": "text",
                "text": prompt
            },
            {
                "type": "image_url",
                "image_url": {
                    "url": image_url
                }
            }
        ]

        # 创建视频生成任务
        try:
            create_result = self.client.content_generation.tasks.create(
                model=self.model,
                content=content,
                generate_audio=self.generate_audio,
                ratio=self.ratio,
                duration=duration,
                watermark=self.watermark
            )
            print(f"    任务创建成功: {create_result}")
        except Exception as e:
            raise ValueError(f"创建视频生成任务失败: {str(e)}")

        # 获取任务 ID（火山引擎返回的是 Pydantic 对象，不是字典）
        task_id = create_result.id if hasattr(create_result, 'id') else None
        if not task_id:
            raise ValueError(f"API返回格式错误，未找到任务ID: {create_result}")

        print(f"    任务已提交: {task_id}")

        # 轮询任务状态并下载
        return self._poll_and_download(task_id, output_path)

    def _prepare_image(self, image_path: str) -> str:
        """
        准备图像：转换为 base64 或上传到云端

        Args:
            image_path: 图像路径

        Returns:
            图像 URL（data URI 或云端 URL）
        """
        # 读取图像
        img = Image.open(image_path)

        # 压缩图像
        buffer = io.BytesIO()
        if img.mode in ('RGBA', 'LA', 'P'):
            background = Image.new('RGB', img.size, (255, 255, 255))
            background.paste(img, mask=img.split()[-1] if img.mode in ('RGBA', 'LA') else None)
            img = background

        # 保存为 JPEG，质量 85
        img.save(buffer, format='JPEG', quality=85, optimize=True)
        image_bytes = buffer.getvalue()

        # 转换为 base64
        image_base64 = base64.b64encode(image_bytes).decode('utf-8')

        print(f"    [SIZE] 图像大小: {len(image_bytes) / 1024:.1f} KB")

        # 返回 data URI
        return f"data:image/jpeg;base64,{image_base64}"

    def _poll_and_download(self, task_id: str, output_path: str) -> str:
        """
        轮询任务状态并下载结果

        Args:
            task_id: 任务 ID
            output_path: 输出路径

        Returns:
            视频文件路径
        """
        start_time = time.time()

        while time.time() - start_time < self.max_wait:
            try:
                # 查询任务状态（使用 get 方法，参数名为 task_id）
                result = self.client.content_generation.tasks.get(task_id=task_id)

                # 火山引擎返回的是 Pydantic 对象，需要访问属性而不是字典键
                status = result.status.lower() if hasattr(result, 'status') else ''
                elapsed = int(time.time() - start_time)

                print(f"    视频生成中... 状态: {status}, 已等待: {elapsed}s/{self.max_wait}s")

                # 检查是否成功
                if status in ['success', 'completed', 'succeeded', 'finished']:
                    # 获取视频 URL（从 content.video_url 获取）
                    video_url = None
                    if hasattr(result, 'content') and hasattr(result.content, 'video_url'):
                        video_url = result.content.video_url
                    elif hasattr(result, 'video_url'):
                        video_url = result.video_url

                    if video_url:
                        return self._download_video(video_url, output_path)
                    else:
                        print(f"    视频完成但未找到URL，完整响应: {result}")
                        raise ValueError(f"Video completed but no URL found: {result}")

                elif status in ['failed', 'error', 'failure']:
                    error_msg = getattr(result, 'error', getattr(result, 'message', 'Unknown error'))
                    print(f"    视频生成失败: {error_msg}")
                    print(f"    完整响应: {result}")
                    raise ValueError(f"Video generation failed: {error_msg}")

                elif status in ['cancelled', 'canceled']:
                    raise ValueError("Video generation was cancelled")

                # 等待后继续轮询
                time.sleep(self.poll_interval)

            except Exception as e:
                if "Video generation failed" in str(e) or "cancelled" in str(e):
                    raise
                print(f"    查询任务状态失败: {e}")
                time.sleep(self.poll_interval)

        raise TimeoutError(f"Video generation timed out after {self.max_wait} seconds")

    def _download_video(self, url: str, output_path: str) -> str:
        """
        下载视频文件

        Args:
            url: 视频 URL
            output_path: 输出路径

        Returns:
            视频文件路径
        """
        import httpx

        Path(output_path).parent.mkdir(parents=True, exist_ok=True)

        print(f"    下载视频: {url[:50]}...")

        with httpx.Client(timeout=120.0) as client:
            response = client.get(url)
            response.raise_for_status()

            with open(output_path, 'wb') as f:
                f.write(response.content)

        print(f"    ✓ 视频已保存: {output_path}")
        return output_path

