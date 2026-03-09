"""
视频生成API客户端
支持 MiniMax-Hailuo-2.3、Google Veo 3.1 和火山引擎豆包 SeeDance 1.5 Pro 模型进行图生视频
"""
import os
import base64
import httpx
import time
from pathlib import Path
from typing import Optional, Tuple
import yaml
from dotenv import load_dotenv

# 导入火山引擎视频生成器
from .doubao_video_generator import DoubaoVideoGenerator


class VideoGeneratorAPI:
    """视频生成器 - 支持多种视频生成模型"""

    def __init__(
        self,
        config_path: Optional[str] = None,
        audio_generation_override: Optional[bool] = None,
    ):
        load_dotenv()

        if config_path is None:
            config_path = Path(__file__).parent.parent.parent / "config" / "config.yaml"

        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = yaml.safe_load(f)

        self.video_config = self.config['video_generation']
        if audio_generation_override is not None:
            self.video_config['generate_audio'] = bool(audio_generation_override)
        self.provider = self.video_config.get('provider', 'minimax')

        # 根据 provider 初始化不同的生成器
        if self.provider == 'doubao':
            # 使用火山引擎豆包
            self.doubao_generator = DoubaoVideoGenerator(self.video_config)
            print(f"  [OK] Video generator initialized (provider: doubao, model: {self.video_config.get('model')})")
        else:
            # 使用原有的 MiniMax 或 Veo
            self.base_url = self.video_config.get('base_url', 'https://ai.t8star.cn/minimax/v1/video_generation')
            self.api_key = os.getenv(self.video_config.get('api_key_env', 'VEO_API_KEY'))
            self.model = self.video_config.get('model', 'hailuo-2.3')
            self.duration = self.video_config.get('duration', 6)
            self.timeout = self.video_config.get('timeout', 3600)

            # 重试配置
            retry_config = self.video_config.get('retry', {})
            self.max_retries = retry_config.get('max_retries', 3)
            self.retry_delay = retry_config.get('retry_delay', 10)
            self.backoff_multiplier = retry_config.get('backoff_multiplier', 1.5)

            # 轮询配置
            polling_config = self.video_config.get('polling', {})
            self.poll_interval = polling_config.get('interval', 20)
            self.max_wait = polling_config.get('max_wait', 3600)

            # 连接和读取超时
            self.connect_timeout = 60.0
            self.read_timeout = 300.0

            if not self.api_key:
                raise ValueError(f"API key not found. Please set {self.video_config.get('api_key_env')} environment variable.")

            print(f"  [OK] Video generator initialized (model: {self.model}, provider: {self.provider})")
    
    def generate_transition(
        self,
        from_image_path: str,
        to_image_path: str,
        prompt: str,
        output_path: str,
        duration: Optional[int] = None
    ) -> str:
        """
        生成两个关键帧之间的过渡视频（首尾帧约束）
        
        Args:
            from_image_path: 起始关键帧图像路径
            to_image_path: 结束关键帧图像路径
            prompt: 运镜/过渡描述提示词
            output_path: 输出视频路径
            duration: 视频时长(秒)
            
        Returns:
            生成的视频文件路径
        """
        # 如果是火山引擎豆包，降级为单帧生成（豆包不支持首尾帧约束）
        if self.provider == 'doubao':
            print(f"    [INFO] Doubao SeeDance 不支持首尾帧约束，降级为单帧模式（使用首帧）")
            return self.doubao_generator.generate_from_image(
                image_path=from_image_path,
                prompt=prompt,
                output_path=output_path,
                duration=duration
            )

        if duration is None:
            duration = self.duration

        # 读取并压缩两张图像
        from PIL import Image
        import io

        # 处理起始帧 - 转换为 16:9 比例
        img_start = Image.open(from_image_path)
        img_start = self._convert_to_16_9(img_start)

        buffer_start = io.BytesIO()
        if img_start.mode in ('RGBA', 'LA', 'P'):
            background = Image.new('RGB', img_start.size, (255, 255, 255))
            background.paste(img_start, mask=img_start.split()[-1] if img_start.mode in ('RGBA', 'LA') else None)
            img_start = background
        img_start.save(buffer_start, format='JPEG', quality=85, optimize=True)
        start_bytes = buffer_start.getvalue()
        
        start_base64 = base64.b64encode(start_bytes).decode('utf-8')
        
        # 处理结束帧 - 转换为 16:9 比例
        img_end = Image.open(to_image_path)
        img_end = self._convert_to_16_9(img_end)

        buffer_end = io.BytesIO()
        if img_end.mode in ('RGBA', 'LA', 'P'):
            background = Image.new('RGB', img_end.size, (255, 255, 255))
            background.paste(img_end, mask=img_end.split()[-1] if img_end.mode in ('RGBA', 'LA') else None)
            img_end = background
        img_end.save(buffer_end, format='JPEG', quality=85, optimize=True)
        end_bytes = buffer_end.getvalue()
        
        end_base64 = base64.b64encode(end_bytes).decode('utf-8')
        
        print(f"    [SIZE] Start frame: {len(start_bytes) / 1024:.1f} KB")
        print(f"    [SIZE] End frame: {len(end_bytes) / 1024:.1f} KB")
        print(f"    调用 {self.model} 生成首尾帧约束视频...")
        
        # 构建请求payload（包含首尾帧）
        payload = {
            "prompt": prompt,
            "model": self.model,
            "images": [
                f"data:image/jpeg;base64,{start_base64}",
                f"data:image/jpeg;base64,{end_base64}"
            ]
        }

        # veo3.1 和 veo3.1-pro 特定参数（根据API文档）
        if self.model.startswith("veo3.1") or self.model.startswith("veo3-") or self.model.startswith("veo2-"):
            # aspect_ratio: "16:9" 或 "9:16"
            aspect_ratio = self.video_config.get('aspect_ratio', '16:9')
            payload["aspect_ratio"] = aspect_ratio

            # duration: 视频时长（秒）
            if duration:
                payload["duration"] = duration
                print(f"    设置视频时长: {duration}秒")

            # enhance_prompt: 是否优化提示词（中文转英文）
            enhance_prompt = self.video_config.get('enhance_prompt', False)
            if enhance_prompt:
                payload["enhance_prompt"] = enhance_prompt

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

        # 发送请求，带重试机制
        max_retries = 3
        result = None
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
                        f"{self.base_url}/videos/generations",
                        headers=headers,
                        json=payload
                    )
                    print(f"    响应状态码: {response.status_code}")

                    # 检查响应状态
                    if response.status_code != 200:
                        print(f"    响应内容: {response.text[:500]}")
                        response.raise_for_status()

                    # 尝试解析 JSON
                    try:
                        result = response.json()
                        print(f"    响应内容: {result}")
                        break
                    except Exception as json_error:
                        print(f"    JSON 解析失败: {json_error}")
                        print(f"    原始响应内容: {response.text[:500]}")

                        # 如果响应看起来像是被截断的 JSON，重试
                        if attempt < max_retries - 1:
                            print(f"    响应可能不完整，等待 5 秒后重试...")
                            time.sleep(5)
                            continue
                        else:
                            raise ValueError(f"API 返回了无效的 JSON 响应: {response.text[:200]}")

            except (httpx.TimeoutException, httpx.ConnectError) as e:
                print(f"    尝试 {attempt + 1}/{max_retries} 失败: {e}")
                if attempt == max_retries - 1:
                    raise e
                time.sleep(5)
            except httpx.HTTPStatusError as e:
                print(f"    HTTP 错误: {e}")
                if attempt == max_retries - 1:
                    raise e
                time.sleep(5)

        # 检查响应
        if result is None:
            raise ValueError("所有重试都失败了，未能获取有效的 API 响应")

        task_id = result.get('task_id')
        if not task_id:
            raise ValueError(f"API返回格式错误，未找到task_id: {result}")

        print(f"    任务已提交: {task_id}")
        
        # 轮询任务状态并下载
        return self._poll_and_download(task_id, output_path)
    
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
        # 如果是火山引擎豆包，直接调用豆包生成器
        if self.provider == 'doubao':
            return self.doubao_generator.generate_from_image(
                image_path=image_path,
                prompt=prompt,
                output_path=output_path,
                duration=duration
            )

        # 原有的 MiniMax 和 Veo 逻辑
        if duration is None:
            duration = self.duration
        
        # 读取图像并压缩
        from PIL import Image
        import io
        
        img = Image.open(image_path)

        # 调整尺寸 - 确保 16:9 比例
        target_width = 1280
        target_height = 720

        # 如果图片不是 16:9 比例，先裁剪到 16:9
        img_ratio = img.size[0] / img.size[1]
        target_ratio = 16 / 9

        if abs(img_ratio - target_ratio) > 0.01:  # 如果比例不匹配
            if img_ratio > target_ratio:  # 图片太宽，裁剪宽度
                new_width = int(img.size[1] * target_ratio)
                left = (img.size[0] - new_width) // 2
                img = img.crop((left, 0, left + new_width, img.size[1]))
            else:  # 图片太高，裁剪高度
                new_height = int(img.size[0] / target_ratio)
                top = (img.size[1] - new_height) // 2
                img = img.crop((0, top, img.size[0], top + new_height))
            print(f"    [CROP] Cropped to 16:9 ratio: {img.size}")

        # 调整到目标尺寸
        if img.size[0] > target_width or img.size[1] > target_height:
            img.thumbnail((target_width, target_height), Image.Resampling.LANCZOS)
            print(f"    [RESIZE] Image resized: {img.size}")
        
        # 压缩为JPEG - 降低质量以减小文件大小
        buffer = io.BytesIO()
        if img.mode in ('RGBA', 'LA', 'P'):
            background = Image.new('RGB', img.size, (255, 255, 255))
            background.paste(img, mask=img.split()[-1] if img.mode in ('RGBA', 'LA') else None)
            img = background
        
        # 降低质量从 85 到 60，并启用优化
        img.save(buffer, format='JPEG', quality=60, optimize=True)
        image_bytes = buffer.getvalue()
        
        # 如果还是太大，进一步降低质量
        if len(image_bytes) > 150 * 1024:  # 如果超过 150KB
            buffer = io.BytesIO()
            img.save(buffer, format='JPEG', quality=45, optimize=True)
            image_bytes = buffer.getvalue()
            print(f"    [COMPRESS] Further compression (quality=45)")

        image_base64 = base64.b64encode(image_bytes).decode('utf-8')

        print(f"    [SIZE] Compressed image: {len(image_bytes) / 1024:.1f} KB")
        print(f"    [SIZE] Base64 encoded: {len(image_base64) / 1024:.1f} KB")
        print(f"    调用 {self.model} 生成视频...")
        
        # 根据提供商构建不同的请求
        if self.provider == 'minimax':
            return self._generate_minimax(image_base64, prompt, output_path, duration)
        else:
            return self._generate_veo(image_base64, prompt, output_path, duration)
    
    def _generate_minimax(
        self,
        image_base64: str,
        prompt: str,
        output_path: str,
        duration: int
    ) -> str:
        """使用 MiniMax-Hailuo API 生成视频"""
        payload = {
            "model": self.model,
            "prompt": prompt,
            "first_frame_image": f"data:image/jpeg;base64,{image_base64}"
        }
        
        # 添加可选参数
        if duration:
            payload["duration"] = duration
        
        # 添加分辨率参数
        resolution = self.video_config.get('resolution', '1080P')
        if resolution:
            payload["resolution"] = resolution
        
        # 添加 prompt 优化参数
        prompt_optimizer = self.video_config.get('prompt_optimizer', True)
        payload["prompt_optimizer"] = prompt_optimizer
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        print(f"    请求URL: {self.base_url}")
        print(f"    模型: {self.model}, 分辨率: {resolution}, Prompt优化: {prompt_optimizer}")
        print(f"    请求payload大小: {len(str(payload))} 字符")
        
        # 发送请求
        max_retries = 3
        result = None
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
                        self.base_url,
                        headers=headers,
                        json=payload
                    )
                    print(f"    响应状态码: {response.status_code}")

                    # 如果是 406 错误，打印详细的响应内容
                    if response.status_code == 406:
                        print(f"    [ERROR] 406 error details:")
                        print(f"    响应头: {dict(response.headers)}")
                        try:
                            error_detail = response.json()
                            print(f"    错误内容: {error_detail}")
                        except:
                            print(f"    响应文本: {response.text}")

                    response.raise_for_status()
                    result = response.json()
                    print(f"    响应内容: {result}")
                    break

            except (httpx.TimeoutException, httpx.ConnectError) as e:
                print(f"    尝试 {attempt + 1}/{max_retries} 失败: {e}")
                if attempt == max_retries - 1:
                    raise e
                time.sleep(5)

        # 检查响应
        if result is None:
            raise ValueError("所有重试都失败了，未能获取有效的 API 响应")

        task_id = result.get('task_id')
        if not task_id:
            raise ValueError(f"API返回格式错误，未找到task_id: {result}")

        print(f"    任务已提交: {task_id}")
        
        # 轮询任务状态并下载
        return self._poll_and_download_minimax(task_id, output_path)
    
    def _generate_veo(
        self,
        image_base64: str,
        prompt: str,
        output_path: str,
        duration: int
    ) -> str:
        """使用 Google Veo API 生成视频"""
        payload = {
            "prompt": prompt,
            "model": self.model,
            "images": [f"data:image/jpeg;base64,{image_base64}"]
        }

        # veo3.1 和 veo3.1-pro 特定参数（根据API文档）
        if self.model.startswith("veo3.1") or self.model.startswith("veo3-") or self.model.startswith("veo2-"):
            # aspect_ratio: "16:9" 或 "9:16"
            aspect_ratio = self.video_config.get('aspect_ratio', '16:9')
            payload["aspect_ratio"] = aspect_ratio

            # duration: 视频时长（秒）
            if duration:
                payload["duration"] = duration
                print(f"    设置视频时长: {duration}秒")

            # enhance_prompt: 是否优化提示词（中文转英文）
            enhance_prompt = self.video_config.get('enhance_prompt', False)
            if enhance_prompt:
                payload["enhance_prompt"] = enhance_prompt

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

        # 发送请求
        max_retries = 3
        result = None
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
                        f"{self.base_url}/videos/generations",
                        headers=headers,
                        json=payload
                    )
                    print(f"    响应状态码: {response.status_code}")
                    response.raise_for_status()
                    result = response.json()
                    print(f"    响应内容: {result}")
                    break

            except (httpx.TimeoutException, httpx.ConnectError) as e:
                print(f"    尝试 {attempt + 1}/{max_retries} 失败: {e}")
                if attempt == max_retries - 1:
                    raise e
                time.sleep(5)

        # 检查响应
        if result is None:
            raise ValueError("所有重试都失败了，未能获取有效的 API 响应")

        task_id = result.get('task_id')
        if not task_id:
            raise ValueError(f"API返回格式错误，未找到task_id: {result}")

        print(f"    任务已提交: {task_id}")
        
        # 轮询任务状态并下载
        return self._poll_and_download(task_id, output_path)
    
    def _poll_and_download_minimax(
        self, 
        task_id: str, 
        output_path: str,
        max_wait: Optional[int] = None,
        poll_interval: Optional[int] = None
    ) -> str:
        """轮询 MiniMax 任务状态并下载结果"""
        if max_wait is None:
            max_wait = self.max_wait
        if poll_interval is None:
            poll_interval = self.poll_interval
        
        start_time = time.time()
        
        headers = {"Authorization": f"Bearer {self.api_key}"}
        
        # MiniMax 查询端点：使用 /query/video_generation
        query_url = "https://ai.t8star.cn/minimax/v1/query/video_generation"
        
        with httpx.Client(timeout=60.0) as client:
            while time.time() - start_time < max_wait:
                try:
                    # 使用 GET 请求，task_id 作为查询参数
                    response = client.get(f"{query_url}?task_id={task_id}", headers=headers)
                    response.raise_for_status()
                    result = response.json()
                except Exception as e:
                    elapsed = int(time.time() - start_time)
                    print(f"    等待任务完成... ({elapsed}s/{max_wait}s) - 查询失败: {e}")
                    time.sleep(poll_interval)
                    continue
                
                # 解析响应
                base_resp = result.get('base_resp', {})
                status_code = base_resp.get('status_code', -1)
                status_msg = base_resp.get('status_msg', '')
                status = result.get('status', '').lower()
                
                elapsed = int(time.time() - start_time)
                
                print(f"    视频生成中... 状态: {status}, 状态码: {status_code}, 消息: {status_msg}, 已等待: {elapsed}s/{max_wait}s")
                
                # 检查是否成功
                if status in ['success', 'completed', 'succeeded', 'finished']:
                    # 获取 file_id
                    file_id = result.get('file_id')
                    
                    if file_id:
                        # 使用 file_id 获取视频 URL
                        retrieve_url = f"https://ai.t8star.cn/minimax/v1/files/retrieve?file_id={file_id}"
                        print(f"    获取视频链接: {retrieve_url}")
                        
                        retrieve_response = client.get(retrieve_url, headers=headers)
                        retrieve_response.raise_for_status()
                        retrieve_result = retrieve_response.json()
                        
                        video_url = retrieve_result.get('file', {}).get('download_url')
                        
                        if video_url:
                            return self._download_video(video_url, output_path)
                        else:
                            print(f"    未找到视频URL，完整响应: {retrieve_result}")
                            raise ValueError(f"Video URL not found in retrieve response: {retrieve_result}")
                    else:
                        print(f"    视频完成但未找到file_id，完整响应: {result}")
                        raise ValueError(f"Video completed but no file_id found: {result}")
                
                elif status in ['failed', 'error', 'failure'] or status_code != 0:
                    error_msg = status_msg or result.get('error', 'Unknown error')
                    print(f"    视频生成失败: {error_msg}")
                    print(f"    完整响应: {result}")
                    raise ValueError(f"Video generation failed: {error_msg}")
                
                elif status in ['cancelled', 'canceled']:
                    raise ValueError(f"Video generation was cancelled")
                
                time.sleep(poll_interval)
        
        raise TimeoutError(f"Video generation timed out after {max_wait} seconds")
    
    def _poll_and_download(
        self, 
        task_id: str, 
        output_path: str,
        max_wait: Optional[int] = None,
        poll_interval: Optional[int] = None
    ) -> str:
        """轮询任务状态并下载结果"""
        if max_wait is None:
            max_wait = self.max_wait  # 使用配置中的超时时间
        if poll_interval is None:
            poll_interval = self.poll_interval  # 使用配置中的轮询间隔
        
        start_time = time.time()
        
        headers = {"Authorization": f"Bearer {self.api_key}"}
        
        with httpx.Client(timeout=60.0) as client:
            while time.time() - start_time < max_wait:
                # 根据API文档，查询任务状态的端点可能是
                endpoints_to_try = [
                    f"{self.base_url}/videos/generations/{task_id}",
                    f"{self.base_url}/videos/{task_id}",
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
                    elapsed = int(time.time() - start_time)
                    print(f"    等待任务完成... ({elapsed}s/{max_wait}s) - 状态: 无响应")
                    time.sleep(poll_interval)
                    continue
                
                status = result.get('status', '').lower()
                progress = result.get('progress', 0)
                elapsed = int(time.time() - start_time)
                
                print(f"    视频生成中... 状态: {status}, 进度: {progress}%, 已等待: {elapsed}s/{max_wait}s")
                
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
                
                elif status in ['failed', 'error', 'failure']:
                    error_msg = result.get('error', result.get('message', result.get('error_message', 'Unknown error')))
                    fail_reason = result.get('fail_reason', '')
                    
                    # veo3.1错误处理（更宽松的政策）
                    if fail_reason == 'TECHNICAL_ERROR':
                        error_msg = "技术错误，请稍后重试"
                    elif fail_reason == 'QUOTA_EXCEEDED':
                        error_msg = "API配额已用完，请检查账户余额"
                    elif fail_reason == 'INVALID_INPUT':
                        error_msg = "输入格式错误，请检查图像和提示词"
                    elif fail_reason == 'TIMEOUT' or 'TIMED_OUT' in fail_reason:
                        error_msg = "生成超时，这通常是由于内容过于复杂或服务器负载过高。建议：1) 简化提示词 2) 减少运镜复杂度 3) 稍后重试"
                    elif fail_reason == 'CONTENT_VIOLATION':
                        error_msg = "内容违规，请检查提示词和图像内容"
                    elif fail_reason == 'COPYRIGHT_VIOLATION':
                        error_msg = "版权违规，请避免使用受版权保护的内容"
                    elif fail_reason == 'CELEBRITY_DETECTED':
                        error_msg = "检测到名人内容，请避免使用活着的名人"
                    elif fail_reason == 'PUBLIC_ERROR_PROMINENT_PEOPLE_UPLOAD':
                        error_msg = "检测到知名人物，Google Veo API 不允许使用包含名人或公众人物的图片。请使用不包含真实人物面孔的图片，或使用虚拟角色。"
                    elif 'PUBLIC_ERROR_PROMINENT_PEOPLE' in fail_reason or 'PROMINENT_PEOPLE' in fail_reason:
                        error_msg = "检测到知名人物内容，Google Veo API 不允许生成包含名人或公众人物的视频。请修改提示词，避免使用真实人物描述，改用虚拟角色或抽象描述。"
                    elif fail_reason == 'PUBLIC_ERROR_AUDIO_FILTERED':
                        error_msg = "音频内容被过滤，可能包含不合适的内容。请检查提示词中是否有敏感词汇。"
                    elif fail_reason == 'PUBLIC_ERROR_CONTENT_FILTERED':
                        error_msg = "内容被过滤，可能包含不合适的内容。请检查提示词和图像内容。"
                    elif fail_reason == 'PUBLIC_ERROR_SAFETY_FILTERED':
                        error_msg = "内容安全检查未通过，请修改提示词或图像内容。"
                    elif fail_reason:
                        error_msg = f"生成失败: {fail_reason} - {error_msg}"
                    
                    print(f"    视频生成失败: {error_msg}")
                    print(f"    失败原因: {fail_reason}")
                    print(f"    完整响应: {result}")
                    
                    # 对于知名人物错误，标记为不可重试
                    if 'PROMINENT_PEOPLE' in fail_reason:
                        raise ValueError(f"UNRETRYABLE: {error_msg}")
                    
                    raise ValueError(f"Video generation failed: {error_msg}")
                
                elif status in ['cancelled', 'canceled']:
                    raise ValueError(f"Video generation was cancelled")
                
                # 如果状态是failure但进度是100%，也应该失败
                if progress == 100 and status not in ['completed', 'succeeded', 'success', 'finished']:
                    fail_reason = result.get('fail_reason', '')
                    error_msg = result.get('error', result.get('message', f'Task completed with status: {status}'))
                    
                    # veo3.1错误处理（更宽松的政策）
                    if fail_reason == 'TECHNICAL_ERROR':
                        error_msg = "技术错误，请稍后重试"
                    elif fail_reason == 'QUOTA_EXCEEDED':
                        error_msg = "API配额已用完，请检查账户余额"
                    elif fail_reason == 'INVALID_INPUT':
                        error_msg = "输入格式错误，请检查图像和提示词"
                    elif fail_reason == 'TIMEOUT' or 'TIMED_OUT' in fail_reason:
                        error_msg = "生成超时，这通常是由于内容过于复杂或服务器负载过高。建议：1) 简化提示词 2) 减少运镜复杂度 3) 稍后重试"
                    elif fail_reason == 'PUBLIC_ERROR_PROMINENT_PEOPLE_UPLOAD':
                        error_msg = "检测到知名人物，Google Veo API 不允许使用包含名人或公众人物的图片。请使用不包含真实人物面孔的图片，或使用虚拟角色。"
                    elif 'PUBLIC_ERROR_PROMINENT_PEOPLE' in fail_reason or 'PROMINENT_PEOPLE' in fail_reason:
                        error_msg = "检测到知名人物内容，Google Veo API 不允许生成包含名人或公众人物的视频。请修改提示词，避免使用真实人物描述，改用虚拟角色或抽象描述。"
                    elif fail_reason:
                        error_msg = f"生成失败: {fail_reason} - {error_msg}"
                    
                    print(f"    任务完成但状态异常: {status}")
                    print(f"    失败原因: {fail_reason}")
                    print(f"    完整响应: {result}")
                    
                    # 对于知名人物错误，标记为不可重试
                    if 'PROMINENT_PEOPLE' in fail_reason:
                        raise ValueError(f"UNRETRYABLE: {error_msg}")
                    
                    raise ValueError(f"Video generation completed with error status: {status}, error: {error_msg}")
                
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

    def _convert_to_16_9(self, img):
        """
        将图片转换为 16:9 比例

        策略：
        1. 如果图片已经是 16:9，直接缩放到目标尺寸
        2. 如果图片是正方形或其他比例，智能裁剪为 16:9

        Args:
            img: PIL Image 对象

        Returns:
            PIL Image 对象（16:9 比例，1920x1080）
        """
        from PIL import Image

        target_width = 1920
        target_height = 1080
        target_ratio = 16 / 9

        original_width, original_height = img.size
        original_ratio = original_width / original_height

        print(f"    [转换] 原始尺寸: {original_width}x{original_height} (比例: {original_ratio:.2f})")

        # 如果已经是 16:9（允许 5% 误差）
        if abs(original_ratio - target_ratio) < 0.1:
            # 直接缩放
            img_resized = img.resize((target_width, target_height), Image.Resampling.LANCZOS)
            print(f"    [转换] 直接缩放到 {target_width}x{target_height}")
            return img_resized

        # 如果图片比 16:9 更宽（如 21:9），裁剪左右
        if original_ratio > target_ratio:
            # 以高度为基准，裁剪宽度
            new_width = int(original_height * target_ratio)
            left = (original_width - new_width) // 2
            img_cropped = img.crop((left, 0, left + new_width, original_height))
            print(f"    [转换] 裁剪宽度: {original_width} → {new_width} (居中裁剪)")

        # 如果图片比 16:9 更窄（如 1:1 正方形或 9:16 竖向），裁剪上下
        else:
            # 以宽度为基准，裁剪高度
            new_height = int(original_width / target_ratio)
            top = (original_height - new_height) // 2
            img_cropped = img.crop((0, top, original_width, top + new_height))
            print(f"    [转换] 裁剪高度: {original_height} → {new_height} (居中裁剪)")

        # 缩放到目标尺寸
        img_resized = img_cropped.resize((target_width, target_height), Image.Resampling.LANCZOS)
        print(f"    [转换] 最终尺寸: {target_width}x{target_height} (16:9)")

        return img_resized
