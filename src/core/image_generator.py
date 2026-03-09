"""
图像生成API客户端
支持多种图像生成模型:
- Gemini 3 Pro Image Preview (1K/2K/4K)
- nano-banana-2-4k (OpenAI 兼容)
- dall-e-3 (OpenAI 兼容)
"""
import os
import base64
import httpx
import time
import re
import io
import threading
import logging
from pathlib import Path
from typing import Any, Optional, List
from PIL import Image
from io import BytesIO
import yaml
from dotenv import load_dotenv

logger = logging.getLogger(__name__)


class ImageGenerator:
    """图像生成器 - 支持多种图像生成 API"""

    def __init__(self, config_path: Optional[str] = None):
        load_dotenv()

        if config_path is None:
            config_path = Path(__file__).parent.parent.parent / "config" / "config.yaml"

        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = yaml.safe_load(f)

        self.image_config = self.config['image_generation']
        self.provider = self.image_config.get('provider', 'api')
        self.base_url = self.image_config.get('base_url', 'https://ai.t8star.cn/v1')
        self.api_key = os.getenv(self.image_config.get('api_key_env', 'OPENAI_API_KEY'))
        self.model = self.image_config.get('model', 'nano-banana-2-4k')
        self.timeout = self.image_config.get('timeout', 300)
        self.ssl_verify = self._parse_bool(
            os.getenv("IMAGE_SSL_VERIFY"),
            self.image_config.get("ssl_verify", True),
        )
        self.http_trust_env = self._parse_bool(
            os.getenv("IMAGE_HTTP_TRUST_ENV"),
            self.image_config.get("trust_env", True),
        )

        if not self.ssl_verify:
            logger.warning("⚠️ IMAGE_SSL_VERIFY=false: 已关闭 TLS 证书校验，仅建议临时排障使用")

        if not self.api_key:
            raise ValueError(f"API key not found. Please set {self.image_config.get('api_key_env')} environment variable.")

        # 根据 provider 初始化不同的客户端
        if self.provider == 'gemini':
            self._init_gemini_client()
        elif self.provider == 'dashscope':
            self._init_dashscope_client()
        else:
            self._init_openai_client()

        # 初始化图生图配置
        self._init_image_edit_config()

        # 初始化多 key 轮询（线程安全）
        self._init_key_rotation()

    @staticmethod
    def _parse_bool(value: Any, default: bool) -> bool:
        """Parse bool-like values from env/config safely."""
        if value is None:
            return default
        if isinstance(value, bool):
            return value
        text = str(value).strip().lower()
        if text in {"1", "true", "yes", "y", "on"}:
            return True
        if text in {"0", "false", "no", "n", "off"}:
            return False
        return default

    def _create_httpx_client(
        self,
        timeout: Optional[Any] = None,
        follow_redirects: bool = False,
    ) -> httpx.Client:
        """Create httpx client with unified SSL/proxy behavior."""
        return httpx.Client(
            timeout=self.timeout if timeout is None else timeout,
            follow_redirects=follow_redirects,
            verify=self.ssl_verify,
            trust_env=self.http_trust_env,
        )

    def _init_gemini_client(self):
        """初始化 Gemini 客户端"""
        try:
            from google import genai
            from google.genai import types
            self.genai = genai
            self.genai_types = types

            # 获取图像尺寸配置
            self.image_size = self.image_config.get('image_size', '2K')
            if isinstance(self.image_size, list):
                # 如果是列表格式 [1024, 1024]，转换为 1K/2K/4K
                size = max(self.image_size)
                if size <= 1024:
                    self.image_size = '1K'
                elif size <= 2048:
                    self.image_size = '2K'
                else:
                    self.image_size = '4K'

            # 验证图像尺寸
            if self.image_size.upper() not in {'1K', '2K', '4K'}:
                print(f"    ⚠️ 无效的图像尺寸 {self.image_size}，使用默认值 2K")
                self.image_size = '2K'

            # 获取宽高比配置
            self.aspect_ratio = self.image_config.get('aspect_ratio', '16:9')
            self._target_ratio = self._parse_aspect_ratio(self.aspect_ratio)

            # 获取图生图配置（如果存在）
            self.image_edit_config = self.config.get('image_edit', {})
            self.edit_provider = self.image_edit_config.get('provider', self.provider)
            self.edit_base_url = self.image_edit_config.get('base_url', self.base_url)
            self.edit_api_key_env = self.image_edit_config.get('api_key_env', self.image_config.get('api_key_env'))
            self.edit_api_key = os.getenv(self.edit_api_key_env) if self.edit_api_key_env else self.api_key
            self.edit_model = self.image_edit_config.get('model', self.model)
            self.edit_image_size = self.image_edit_config.get('image_size', self.image_size)
            self.edit_aspect_ratio = self.image_edit_config.get('aspect_ratio', self.aspect_ratio)

            # 如果图生图尺寸是列表格式，转换为 1K/2K/4K
            if isinstance(self.edit_image_size, list):
                size = max(self.edit_image_size)
                if size <= 1024:
                    self.edit_image_size = '1K'
                elif size <= 2048:
                    self.edit_image_size = '2K'
                else:
                    self.edit_image_size = '4K'

            print(f"  [OK] Gemini 图像生成器初始化成功 (model: {self.model}, size: {self.image_size}, ratio: {self.aspect_ratio})")
            if self.edit_provider == 'gemini':
                print(f"  [OK] Gemini 图生图配置: model={self.edit_model}, size={self.edit_image_size}, ratio={self.edit_aspect_ratio}")

        except ImportError:
            raise ImportError("请安装 google-genai 库: pip install google-genai")

    def _init_openai_client(self):
        """初始化 OpenAI 兼容客户端（使用 httpx 直接调用）"""
        self.image_size = self.image_config.get('image_size', [1792, 1008])
        self.quality = self.image_config.get('quality', 'hd')
        self.aspect_ratio = self.image_config.get('aspect_ratio', '16:9')
        self._target_ratio = self._parse_aspect_ratio(self.aspect_ratio)

        print(f"  [OK] OpenAI 兼容图像生成器初始化成功 (model: {self.model}, ratio: {self.aspect_ratio})")

    def _init_image_edit_config(self):
        """初始化图生图配置"""
        self.image_edit_config = self.config.get('image_edit', {})
        self.edit_provider = self.image_edit_config.get('provider', self.provider)
        self.edit_base_url = self.image_edit_config.get('base_url', self.base_url)
        self.edit_api_key_env = self.image_edit_config.get('api_key_env', self.image_config.get('api_key_env'))
        self.edit_api_key = os.getenv(self.edit_api_key_env) if self.edit_api_key_env else self.api_key
        self.edit_model = self.image_edit_config.get('model', self.model)
        self.edit_image_size = self.image_edit_config.get('image_size', self.image_size)
        self.edit_timeout = self.image_edit_config.get('timeout', self.timeout)

        if self.edit_provider == 'nanobanana_chat':
            print(f"  [OK] Nano-Banana Chat 图生图配置: model={self.edit_model}")

    def _init_key_rotation(self):
        """初始化多 key 轮询负载均衡"""
        # 文生图 key 列表
        api_key_env_list = self.image_config.get('api_key_env_list', [])
        self._api_keys = [os.getenv(env) for env in api_key_env_list if os.getenv(env)]
        if not self._api_keys:
            self._api_keys = [self.api_key]

        # 图生图 key 列表
        edit_key_env_list = self.image_edit_config.get('api_key_env_list', [])
        self._edit_api_keys = [os.getenv(env) for env in edit_key_env_list if os.getenv(env)]
        if not self._edit_api_keys:
            self._edit_api_keys = [self.edit_api_key] if hasattr(self, 'edit_api_key') and self.edit_api_key else self._api_keys

        # 轮询计数器（线程安全）
        self._key_index = 0
        self._edit_key_index = 0
        self._key_lock = threading.Lock()

        if len(self._api_keys) > 1:
            masked = [f"...{k[-4:]}" for k in self._api_keys]
            logger.info(f"  [OK] 图像生成多 key 轮询已启用: {len(self._api_keys)} 个 key ({', '.join(masked)})")
        if len(self._edit_api_keys) > 1:
            masked = [f"...{k[-4:]}" for k in self._edit_api_keys]
            logger.info(f"  [OK] 图生图多 key 轮询已启用: {len(self._edit_api_keys)} 个 key ({', '.join(masked)})")

    def _next_api_key(self) -> str:
        """线程安全的 round-robin 选择下一个文生图 API key"""
        with self._key_lock:
            key = self._api_keys[self._key_index % len(self._api_keys)]
            self._key_index += 1
        return key

    def _next_edit_api_key(self) -> str:
        """线程安全的 round-robin 选择下一个图生图 API key"""
        with self._key_lock:
            key = self._edit_api_keys[self._edit_key_index % len(self._edit_api_keys)]
            self._edit_key_index += 1
        return key

    def _init_dashscope_client(self):
        """初始化 DashScope 客户端"""
        try:
            import dashscope
            self.dashscope = dashscope

            # 设置 API Key
            dashscope.api_key = self.api_key

            # 设置 base_url
            if self.base_url:
                dashscope.base_http_api_url = self.base_url

            # 获取图像尺寸配置
            self.image_size = self.image_config.get('image_size', [1664, 928])

            # 获取 qwen-image-plus 特有参数
            self.prompt_extend = self.image_config.get('prompt_extend', True)
            self.watermark = self.image_config.get('watermark', False)
            self.negative_prompt = self.image_config.get('negative_prompt', ' ')

            # 获取图生图配置
            self.image_edit_config = self.config.get('image_edit', {})
            self.edit_model = self.image_edit_config.get('model', 'qwen-image-edit-max')
            self.edit_prompt_extend = self.image_edit_config.get('prompt_extend', True)
            self.edit_watermark = self.image_edit_config.get('watermark', False)
            self.edit_negative_prompt = self.image_edit_config.get('negative_prompt', ' ')
            self.edit_n = self.image_edit_config.get('n', 1)

            print(f"  [OK] DashScope 图像生成器初始化成功 (model: {self.model}, edit_model: {self.edit_model})")

        except ImportError:
            raise ImportError("请安装 dashscope 库: pip install dashscope")

    @staticmethod
    def _parse_aspect_ratio(ratio_str: str) -> float:
        """解析宽高比字符串为浮点数，如 '16:9' → 1.778"""
        try:
            w, h = ratio_str.split(':')
            return float(w) / float(h)
        except Exception:
            return 16.0 / 9.0

    def _enforce_aspect_ratio(self, image: Image.Image, tolerance: float = 0.05) -> Image.Image:
        """
        强制裁剪图像到目标宽高比（v7.10.3）

        如果生成的图像宽高比偏差超过 tolerance，居中裁剪到目标比例。
        """
        target = getattr(self, '_target_ratio', 16.0 / 9.0)
        w, h = image.size
        current = w / h

        if abs(current - target) / target <= tolerance:
            return image

        if current > target:
            # 太宽，裁剪左右
            new_w = int(h * target)
            left = (w - new_w) // 2
            image = image.crop((left, 0, left + new_w, h))
        else:
            # 太高，裁剪上下
            new_h = int(w / target)
            top = (h - new_h) // 2
            image = image.crop((0, top, w, top + new_h))

        return image

    def _prepare_reference_image(self, image_path: str, max_size_mb: float = 5.0, max_dimension: int = 2048) -> tuple[bytes, str]:
        """
        预处理参考图片：压缩大小、调整尺寸、检测格式

        Args:
            image_path: 图片路径
            max_size_mb: 最大文件大小（MB）
            max_dimension: 最大尺寸（宽或高）

        Returns:
            (image_bytes, mime_type): 处理后的图片字节和MIME类型
        """
        # 读取原始图片
        img = Image.open(image_path)
        original_format = img.format

        # 检测MIME类型
        mime_type = "image/jpeg"
        if original_format == "PNG":
            mime_type = "image/png"
        elif original_format == "WEBP":
            mime_type = "image/webp"

        # 获取原始文件大小
        original_size_mb = Path(image_path).stat().st_size / (1024 * 1024)

        # 如果图片尺寸过大，先缩小
        width, height = img.size
        if width > max_dimension or height > max_dimension:
            ratio = min(max_dimension / width, max_dimension / height)
            new_width = int(width * ratio)
            new_height = int(height * ratio)
            img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
            print(f"    📐 调整尺寸: {width}x{height} → {new_width}x{new_height}")

        # 转换为RGB（如果是RGBA）
        if img.mode == "RGBA":
            background = Image.new("RGB", img.size, (255, 255, 255))
            background.paste(img, mask=img.split()[3])
            img = background
        elif img.mode != "RGB":
            img = img.convert("RGB")

        # 压缩图片
        buffer = BytesIO()
        quality = 95

        while quality > 20:
            buffer.seek(0)
            buffer.truncate()
            img.save(buffer, format="JPEG", quality=quality, optimize=True)
            size_mb = buffer.tell() / (1024 * 1024)

            if size_mb <= max_size_mb:
                break

            quality -= 10

        final_size_mb = buffer.tell() / (1024 * 1024)
        if original_size_mb > max_size_mb:
            print(f"    🗜️ 压缩图片: {original_size_mb:.2f}MB → {final_size_mb:.2f}MB (quality={quality})")

        # 如果压缩后使用JPEG，更新MIME类型
        if quality < 95:
            mime_type = "image/jpeg"

        return buffer.getvalue(), mime_type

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
            size: 图像尺寸 (Gemini: "1K"/"2K"/"4K", OpenAI: "1024x1024")
            n: 生成数量

        Returns:
            PIL Image 列表
        """
        if self.provider == 'gemini':
            return self._generate_gemini(prompt, output_path, size, n)
        elif self.provider == 'dashscope':
            return self._generate_dashscope(prompt, output_path, size, n)
        else:
            return self._generate_openai(prompt, output_path, size, n)

    def _generate_gemini(
        self,
        prompt: str,
        output_path: Optional[str] = None,
        size: Optional[str] = None,
        n: int = 1
    ) -> List[Image.Image]:
        """使用 Gemini API 生成图像"""
        if size is None:
            size = self.image_size

        # 验证尺寸
        if size.upper() not in {'1K', '2K', '4K'}:
            print(f"    ⚠️ 无效的图像尺寸 {size}，使用配置值 {self.image_size}")
            size = self.image_size

        print(f"    调用 {self.model} 生成图像 (尺寸: {size})...")

        images = []

        # Gemini 不支持批量生成，需要循环调用
        for i in range(n):
            if n > 1:
                print(f"    生成第 {i+1}/{n} 张图像...")

            try:
                # 构建请求内容
                contents = [
                    self.genai_types.Content(
                        role="user",
                        parts=[self.genai_types.Part.from_text(text=prompt)]
                    )
                ]

                # 配置
                config = self.genai_types.GenerateContentConfig(
                    response_modalities=["IMAGE", "TEXT"],
                    image_config=self.genai_types.ImageConfig(
                        image_size=size.upper(),
                        aspect_ratio=self.aspect_ratio
                    )
                )

                # 尝试两种认证方式
                image_bytes = None
                last_error = None
                rotated_key = self._next_api_key()

                # 方式1: 使用 API Key（推荐）
                try:
                    client = self.genai.Client(
                        api_key=rotated_key,
                        http_options=self.genai_types.HttpOptions(
                            base_url=self.base_url or None,
                            timeout=self.timeout * 1000  # 转换为毫秒
                        )
                    )
                    response = client.models.generate_content(
                        model=self.model,
                        contents=contents,
                        config=config
                    )
                    image_bytes = self._extract_image_from_response(response)

                    if image_bytes:
                        print(f"    [OK] 使用 API Key 认证成功")

                except Exception as e1:
                    last_error = e1
                    print(f"    [WARNING] API Key 认证失败: {str(e1)[:100]}")
                    print(f"    尝试 Bearer Token 认证...")

                    # 方式2: 使用 Bearer Token（备用）
                    try:
                        client = self.genai.Client(
                            vertexai=True,
                            http_options=self.genai_types.HttpOptions(
                                base_url=self.base_url,
                                timeout=self.timeout * 1000,
                                headers={"Authorization": f"Bearer {rotated_key}"}
                            )
                        )
                        response = client.models.generate_content(
                            model=self.model,
                            contents=contents,
                            config=config
                        )
                        image_bytes = self._extract_image_from_response(response)

                        if image_bytes:
                            print(f"    [OK] 使用 Bearer Token 认证成功")

                    except Exception as e2:
                        print(f"    [WARNING] Bearer Token 认证也失败: {str(e2)[:100]}")
                        raise Exception(f"两种认证方式都失败。\nAPI Key 错误: {str(e1)[:200]}\nBearer Token 错误: {str(e2)[:200]}")

                if image_bytes is None:
                    raise ValueError("模型未返回图像数据")

                # 转换为 PIL Image
                image = Image.open(io.BytesIO(image_bytes))
                # v7.10.3: 强制裁剪到目标宽高比
                image = self._enforce_aspect_ratio(image)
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
                    print(f"    [OK] 图像已保存: {save_path}")
                images.append(image)

            except Exception as e:
                print(f"    [FAILED] 第 {i+1} 张图像生成失败: {e}")
                if n == 1:
                    raise

        return images

    def _extract_image_from_response(self, response) -> Optional[bytes]:
        """从 Gemini 响应中提取图像数据"""
        image_bytes = None
        texts = []

        candidates = getattr(response, "candidates", None) or []
        for cand in candidates:
            content = getattr(cand, "content", None)
            if content is None:
                continue

            parts = getattr(content, "parts", None) or []
            for part in parts:
                # 尝试获取 inline_data
                inline = getattr(part, "inline_data", None)
                if inline is not None:
                    data = getattr(inline, "data", None)
                    if data and image_bytes is None:
                        image_bytes = data

                # 收集文本（可能包含 URL）
                text = getattr(part, "text", None)
                if isinstance(text, str) and text.strip():
                    texts.append(text)

        # 如果没有 inline_data，尝试从文本中提取 URL
        if image_bytes is None and texts:
            urls = re.findall(r"https?://[^\s)]+", "\n".join(texts))
            urls = list(dict.fromkeys([u.strip() for u in urls if u.strip()]))

            if urls:
                print(f"    从响应中找到 {len(urls)} 个图像 URL，尝试下载...")
                timeout = httpx.Timeout(connect=10.0, read=60.0, write=60.0, pool=10.0)

                with self._create_httpx_client(timeout=timeout, follow_redirects=True) as client:
                    for url in urls[:6]:
                        try:
                            resp = client.get(url)
                            if resp.status_code == 200:
                                data = bytes(resp.content or b"")
                                if data:
                                    image_bytes = data
                                    break
                        except Exception as e:
                            print(f"    [WARNING] 下载 URL 失败: {e}")
                            continue

        return image_bytes

    def _generate_dashscope(
        self,
        prompt: str,
        output_path: Optional[str] = None,
        size: Optional[str] = None,
        n: int = 1
    ) -> List[Image.Image]:
        """使用 DashScope API 生成图像"""
        from http import HTTPStatus
        from dashscope import ImageSynthesis
        import requests

        # 确定图像尺寸
        if size is None:
            if isinstance(self.image_size, list):
                size = f"{self.image_size[0]}*{self.image_size[1]}"
            else:
                size = self.image_size
        elif isinstance(size, list):
            size = f"{size[0]}*{size[1]}"

        print(f"    调用 {self.model} 生成图像 (尺寸: {size}, 数量: {n})...")

        try:
            # 调用 ImageSynthesis API（官方方式）
            rsp = ImageSynthesis.call(
                model=self.model,
                prompt=prompt,
                negative_prompt=self.negative_prompt,
                n=n,
                size=size,
                prompt_extend=self.prompt_extend,
                watermark=self.watermark
            )

            if rsp.status_code == HTTPStatus.OK:
                images = []
                for i, result in enumerate(rsp.output.results):
                    # 下载图像
                    image_data = requests.get(result.url).content
                    image = Image.open(BytesIO(image_data))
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
                        print(f"    [OK] 图像已保存: {save_path}")

                print(f"    [OK] 成功生成 {len(images)} 张图像")
                return images
            else:
                error_msg = f"DashScope API 调用失败: status_code={rsp.status_code}, code={rsp.code}, message={rsp.message}"
                print(f"    [FAILED] {error_msg}")
                raise RuntimeError(error_msg)

        except Exception as e:
            print(f"    [FAILED] 图像生成失败: {e}")
            raise

    def _generate_openai(
        self,
        prompt: str,
        output_path: Optional[str] = None,
        size: Optional[str] = None,
        n: int = 1,
        max_retries: int = 5,
        retry_delay: float = 3.0
    ) -> List[Image.Image]:
        """使用代理网关 API 生成图像（匹配文档格式：aspect_ratio 替代 size）"""
        print(f"    调用 {self.model} 生成图像...")

        url = f"{self.base_url}/images/generations"
        last_error = None
        current_delay = retry_delay

        for attempt in range(max_retries):
            try:
                if attempt > 0:
                    print(f"    🔄 重试 {attempt}/{max_retries-1}...")

                api_key = self._next_api_key()
                headers = {
                    'Authorization': f'Bearer {api_key}',
                    'Content-Type': 'application/json'
                }
                payload = {
                    "model": self.model,
                    "prompt": prompt,
                    "aspect_ratio": self.aspect_ratio
                }

                with self._create_httpx_client(timeout=self.timeout) as client:
                    response = client.post(url, json=payload, headers=headers)
                    response.raise_for_status()
                    result = response.json()

                images = self._extract_images_from_api_response(result)
                if not images:
                    raise ValueError("API 未返回图像数据")

                # v7.10.3: 强制裁剪到目标宽高比
                images = [self._enforce_aspect_ratio(img) for img in images]

                for i, image in enumerate(images[:n]):
                    if output_path:
                        if n > 1:
                            path = Path(output_path)
                            save_path = path.parent / f"{path.stem}_{i}{path.suffix}"
                        else:
                            save_path = Path(output_path)
                        save_path.parent.mkdir(parents=True, exist_ok=True)
                        image.save(save_path)
                        print(f"    [OK] 图像已保存: {save_path}")

                return images[:n]

            except Exception as e:
                last_error = e
                error_str = str(e)
                is_retryable = any(code in error_str for code in ['429', '500', '502', '503', '504', 'timeout', 'Timeout', '负载已饱和'])

                if attempt < max_retries - 1 and is_retryable:
                    if '429' in error_str or '负载已饱和' in error_str:
                        current_delay = max(current_delay, 10.0)
                        print(f"    [WARNING] API 限流 (429): {e}")
                        print(f"    ⏳ 等待 {current_delay} 秒后重试...")
                    else:
                        print(f"    [WARNING] 图像生成失败: {e}")
                        print(f"    ⏳ 等待 {current_delay} 秒后重试...")
                    time.sleep(current_delay)
                    current_delay *= 2
                else:
                    print(f"    [FAILED] 图像生成失败: {e}")
                    raise

    def _download_image(self, url: str) -> Image.Image:
        """从 URL 下载图像"""
        with self._create_httpx_client(timeout=60.0) as client:
            response = client.get(url)
            response.raise_for_status()
            return Image.open(BytesIO(response.content))

    def _extract_images_from_api_response(self, result: dict) -> List[Image.Image]:
        """从代理网关 /v1/images/generations 响应中提取图像"""
        images = []
        for img_data in result.get('data', []):
            image = None
            if img_data.get('url'):
                image = self._download_image(img_data['url'])
            elif img_data.get('b64_json'):
                image_bytes = base64.b64decode(img_data['b64_json'])
                image = Image.open(BytesIO(image_bytes))
            if image:
                images.append(image)
        return images

    def generate_with_reference(
        self,
        prompt: str,
        reference_image_path: str,
        output_path: Optional[str] = None,
        strength: float = 0.9,  # v7.5.2.1: 提高到 0.9，增强参考约束
        n: int = 1,
        max_retries: int = 5,
        retry_delay: float = 3.0
    ) -> List[Image.Image]:
        """
        基于参考图像生成新图像 (图生图)
        Gemini 和 OpenAI 兼容 API 都支持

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
        if self.provider == 'gemini':
            return self._generate_gemini_with_reference(
                prompt, reference_image_path, output_path, strength, n
            )
        elif self.provider == 'dashscope':
            return self._generate_dashscope_with_reference(
                prompt, reference_image_path, output_path, n
            )
        elif self.edit_provider == 'nanobanana_chat':
            return self._generate_nanobanana_chat_with_reference(
                prompt, reference_image_path, output_path, n
            )

        return self._generate_openai_with_reference(
            prompt, reference_image_path, output_path, n, max_retries, retry_delay
        )

    def _generate_dashscope_with_reference(
        self,
        prompt: str,
        reference_image_path: str,
        output_path: Optional[str] = None,
        n: int = 1
    ) -> List[Image.Image]:
        """使用 DashScope API 进行图生图（单张参考图）"""
        from http import HTTPStatus
        from dashscope import MultiModalConversation
        import requests

        print(f"    使用 {self.edit_model} 进行图生图（生成{n}张）...")

        # 读取参考图像并转换为 base64
        with open(reference_image_path, 'rb') as f:
            image_data = f.read()
        image_base64 = base64.b64encode(image_data).decode('utf-8')

        # 获取图像格式
        img = Image.open(reference_image_path)
        img_format = img.format.lower() if img.format else 'jpeg'
        mime_type = f"image/{img_format}"

        # 构建 messages（官方格式）
        messages = [
            {
                "role": "user",
                "content": [
                    {"image": f"data:{mime_type};base64,{image_base64}"},
                    {"text": prompt}
                ]
            }
        ]

        try:
            # 调用 MultiModalConversation API（官方方式）
            response = MultiModalConversation.call(
                model=self.edit_model,
                messages=messages,
                n=n,
                watermark=self.edit_watermark,
                negative_prompt=self.edit_negative_prompt,
                prompt_extend=self.edit_prompt_extend
            )

            if response.status_code == HTTPStatus.OK:
                images = []
                # 官方响应格式：response.output.choices[0].message.content
                for i, content in enumerate(response.output.choices[0].message.content):
                    # 下载图像（content 是字典，包含 'image' 键）
                    image_url = content['image']
                    image_data = requests.get(image_url).content
                    image = Image.open(BytesIO(image_data))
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
                        print(f"    [OK] 图生图结果已保存: {save_path}")

                print(f"    [OK] 成功生成 {len(images)} 张图像")
                return images
            else:
                error_msg = f"DashScope API 调用失败: status_code={response.status_code}, code={response.code}, message={response.message}"
                print(f"    [FAILED] {error_msg}")
                raise RuntimeError(error_msg)

        except Exception as e:
            print(f"    [FAILED] 图生图失败: {e}")
            raise

    def _generate_nanobanana_chat_with_reference(
        self,
        prompt: str,
        reference_image_path: str,
        output_path: Optional[str] = None,
        n: int = 1
    ) -> List[Image.Image]:
        """使用 Nano-Banana Edits API 进行图生图（form-data 格式）"""
        print(f"    使用 {self.edit_model} 进行图生图...")

        # v7.15: 添加重试逻辑处理 500 错误
        max_retries = 3
        retry_delay = 5.0

        for attempt in range(max_retries):
            try:
                import mimetypes

                url = f"{self.edit_base_url}/images/edits"
                edit_key = self._next_edit_api_key()

                # 读取并预处理图片（避免超大图导致网关超时）
                image_data, mime_type = self._prepare_reference_image(
                    reference_image_path,
                    max_size_mb=5.0,
                    max_dimension=2048,
                )
                ext = mimetypes.guess_extension(mime_type) or ".jpg"
                file_name = f"reference{ext}"

                # 使用 multipart/form-data 格式
                files = {
                    'image': (file_name, image_data, mime_type),
                }
                data = {
                    'model': self.edit_model,
                    'prompt': prompt,
                    'response_format': 'url',
                }
                headers = {
                    'Authorization': f'Bearer {edit_key}',
                }

                with self._create_httpx_client(timeout=self.edit_timeout) as client:
                    response = client.post(url, files=files, data=data, headers=headers)
                    response.raise_for_status()
                    result = response.json()

                # 从响应中提取图像 URL
                images = []
                if result.get('data'):
                    for item in result['data']:
                        if item.get('url'):
                            images.append(self._download_image(item['url']))
                        elif item.get('b64_json'):
                            img_bytes = base64.b64decode(item['b64_json'])
                            images.append(Image.open(BytesIO(img_bytes)))

                if not images:
                    raise ValueError("API 未返回图像数据")

                # 强制裁剪到目标宽高比
                images = [self._enforce_aspect_ratio(img) for img in images]

                for i, image in enumerate(images[:n]):
                    if output_path:
                        save_path = Path(output_path) if n == 1 else Path(output_path).parent / f"{Path(output_path).stem}_{i+1}{Path(output_path).suffix}"
                        save_path.parent.mkdir(parents=True, exist_ok=True)
                        image.save(save_path)
                        print(f"    [OK] 图生图结果已保存: {save_path}")

                return images[:n]
            except Exception as e:
                error_str = str(e)
                is_retryable = any(
                    token in error_str
                    for token in (
                        "429",
                        "500",
                        "502",
                        "503",
                        "504",
                        "422",
                        "timeout",
                        "Timeout",
                        "timed out",
                        "ReadTimeout",
                        "负载已饱和",
                    )
                )
                if is_retryable and attempt < max_retries - 1:
                    if "429" in error_str or "负载已饱和" in error_str:
                        wait_time = max(retry_delay, 10.0)
                        reason = "429/负载饱和"
                    elif "422" in error_str:
                        wait_time = max(retry_delay, 10.0)
                        reason = "422"
                    else:
                        wait_time = retry_delay
                        reason = "服务端异常/超时"
                    print(f"    ⚠️ 图生图失败（{reason}），重试 {attempt+1}/{max_retries-1}...")
                    time.sleep(wait_time)
                    retry_delay *= 2
                    continue
                print(f"    [FAILED] 图生图失败: {e}")
                raise

    def _extract_images_from_chat_response(self, result: dict) -> List[Image.Image]:
        """从 chat completions 响应中提取图像"""
        images = []
        for choice in result.get('choices', []):
            content = choice.get('message', {}).get('content', '')
            if isinstance(content, str):
                # 提取 base64 图像
                for b64_match in re.finditer(r'data:image/[^;]+;base64,([A-Za-z0-9+/=]+)', content):
                    images.append(Image.open(BytesIO(base64.b64decode(b64_match.group(1)))))
                # 提取图像 URL
                for url in re.findall(r'https?://[^\s\)\"\']+\.(?:png|jpg|jpeg|webp|gif)', content, re.IGNORECASE):
                    try:
                        images.append(self._download_image(url))
                    except:
                        pass
        return images

    def _generate_openai_with_reference(
        self,
        prompt: str,
        reference_image_path: str,
        output_path: Optional[str] = None,
        n: int = 1,
        max_retries: int = 5,
        retry_delay: float = 3.0
    ) -> List[Image.Image]:
        """使用代理网关 chat completions API 进行图生图"""
        print(f"    使用 {self.model} 进行图生图（生成{n}张）...")

        # 读取参考图像转 base64
        with open(reference_image_path, 'rb') as f:
            image_data = f.read()
        image_base64 = base64.b64encode(image_data).decode('utf-8')

        img = Image.open(reference_image_path)
        img_format = img.format.lower() if img.format else 'jpeg'
        mime_type = f"image/{img_format}"

        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{image_base64}"}},
                    {"type": "text", "text": prompt}
                ]
            }
        ]

        url = f"{self.base_url}/chat/completions"
        last_error = None
        current_delay = retry_delay

        for attempt in range(max_retries):
            try:
                if attempt > 0:
                    print(f"    🔄 重试 {attempt}/{max_retries-1}...")

                api_key = self._next_api_key()
                headers = {
                    'Authorization': f'Bearer {api_key}',
                    'Content-Type': 'application/json'
                }
                payload = {
                    "model": self.model,
                    "messages": messages,
                    "max_tokens": 4096
                }

                with self._create_httpx_client(timeout=self.timeout) as client:
                    response = client.post(url, json=payload, headers=headers)
                    response.raise_for_status()
                    result = response.json()

                images = self._extract_images_from_chat_response(result)
                if not images:
                    raise ValueError("API 未返回图像数据")

                # v7.10.3: 强制裁剪到目标宽高比
                images = [self._enforce_aspect_ratio(img) for img in images]

                for i, image in enumerate(images[:n]):
                    if output_path:
                        if n > 1:
                            path = Path(output_path)
                            save_path = path.parent / f"{path.stem}_{i+1}{path.suffix}"
                        else:
                            save_path = Path(output_path)
                        save_path.parent.mkdir(parents=True, exist_ok=True)
                        image.save(save_path)
                        print(f"    [OK] 图生图结果已保存: {save_path}")

                return images[:n]

            except Exception as e:
                last_error = e
                error_str = str(e)
                is_retryable = any(code in error_str for code in ['429', '500', '502', '503', '504', 'timeout', 'Timeout', '负载已饱和'])

                if attempt < max_retries - 1 and is_retryable:
                    if '429' in error_str or '负载已饱和' in error_str:
                        current_delay = max(current_delay, 10.0)
                    print(f"    [WARNING] 图生图失败: {e}")
                    print(f"    ⏳ 等待 {current_delay} 秒后重试...")
                    time.sleep(current_delay)
                    current_delay *= 2
                else:
                    print(f"    [FAILED] 图生图失败: {e}")
                    raise

    def _generate_gemini_with_reference(
        self,
        prompt: str,
        reference_image_path: str,
        output_path: Optional[str] = None,
        strength: float = 0.7,
        n: int = 1
    ) -> List[Image.Image]:
        """使用 Gemini API 进行图生图"""
        # 使用图生图配置（如果存在）
        use_model = self.edit_model if hasattr(self, 'edit_model') else self.model
        use_base_url = self.edit_base_url if hasattr(self, 'edit_base_url') else self.base_url
        use_image_size = self.edit_image_size if hasattr(self, 'edit_image_size') else self.image_size
        use_aspect_ratio = self.edit_aspect_ratio if hasattr(self, 'edit_aspect_ratio') else self.aspect_ratio

        print(f"    使用 {use_model} 进行图生图（生成{n}张，尺寸: {use_image_size}, 比例: {use_aspect_ratio}）...")

        # 读取参考图像
        with open(reference_image_path, 'rb') as f:
            reference_image_data = f.read()

        images = []

        # Gemini 不支持批量生成，需要循环调用
        for i in range(n):
            if n > 1:
                print(f"    生成第 {i+1}/{n} 张图像...")

            try:
                # 构建请求内容（包含参考图像）
                # 注意：from_bytes 需要原始字节数据，不是 base64
                contents = [
                    self.genai_types.Content(
                        role="user",
                        parts=[
                            self.genai_types.Part.from_text(text=prompt),
                            self.genai_types.Part.from_bytes(
                                data=reference_image_data,
                                mime_type="image/jpeg"
                            )
                        ]
                    )
                ]

                # 配置
                config = self.genai_types.GenerateContentConfig(
                    response_modalities=["IMAGE", "TEXT"],
                    image_config=self.genai_types.ImageConfig(
                        image_size=use_image_size.upper(),
                        aspect_ratio=use_aspect_ratio
                    )
                )

                # 尝试两种认证方式
                image_bytes = None
                rotated_edit_key = self._next_edit_api_key()

                try:
                    client = self.genai.Client(
                        api_key=rotated_edit_key,
                        http_options=self.genai_types.HttpOptions(
                            base_url=use_base_url or None,
                            timeout=self.timeout * 1000
                        )
                    )
                    response = client.models.generate_content(
                        model=use_model,
                        contents=contents,
                        config=config
                    )
                    image_bytes = self._extract_image_from_response(response)
                except Exception as e1:
                    print(f"    ⚠️ API Key 认证失败，尝试 Bearer Token 认证...")

                    try:
                        client = self.genai.Client(
                            vertexai=True,
                            http_options=self.genai_types.HttpOptions(
                                base_url=use_base_url,
                                timeout=self.timeout * 1000,
                                headers={"Authorization": f"Bearer {rotated_edit_key}"}
                            )
                        )
                        response = client.models.generate_content(
                            model=use_model,
                            contents=contents,
                            config=config
                        )
                        image_bytes = self._extract_image_from_response(response)
                    except Exception as e2:
                        raise Exception(f"两种认证方式都失败: API Key: {e1}, Bearer: {e2}")

                if image_bytes is None:
                    raise ValueError("模型未返回图像数据")

                # 转换为 PIL Image
                image = Image.open(io.BytesIO(image_bytes))
                # v7.10.3: 强制裁剪到目标宽高比
                image = self._enforce_aspect_ratio(image)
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
                    print(f"    [OK] 图生图结果已保存: {save_path}")

            except Exception as e:
                print(f"    [FAILED] 第 {i+1} 张图像生成失败: {e}")
                if n == 1:
                    raise

        return images

    def generate_with_multiple_references(
        self,
        prompt: str,
        reference_image_paths: List[str],
        output_path: Optional[str] = None,
        strength: float = 0.9,  # v7.5.2.1: 提高到 0.9，增强参考约束
        n: int = 1,
        max_retries: int = 5,
        retry_delay: float = 3.0
    ) -> List[Image.Image]:
        """
        基于多张参考图像生成新图像 (多图生图)
        Gemini 和 OpenAI 兼容 API 都支持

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
        if self.provider == 'gemini':
            return self._generate_gemini_with_multiple_references(
                prompt, reference_image_paths, output_path, strength, n
            )
        elif self.provider == 'dashscope':
            return self._generate_dashscope_with_multiple_references(
                prompt, reference_image_paths, output_path, n
            )
        elif self.edit_provider == 'nanobanana_chat':
            return self._generate_nanobanana_chat_with_multiple_references(
                prompt, reference_image_paths, output_path, n
            )

        return self._generate_openai_with_multiple_references(
            prompt, reference_image_paths, output_path, n, max_retries, retry_delay
        )

    def _generate_dashscope_with_multiple_references(
        self,
        prompt: str,
        reference_image_paths: List[str],
        output_path: Optional[str] = None,
        n: int = 1
    ) -> List[Image.Image]:
        """使用 DashScope API 进行多图生图（1-3张参考图）"""
        from http import HTTPStatus
        from dashscope import MultiModalConversation
        import requests

        # 限制参考图数量为 1-3 张
        if len(reference_image_paths) > 3:
            print(f"    ⚠️ DashScope 最多支持 3 张参考图，将只使用前 3 张")
            reference_image_paths = reference_image_paths[:3]

        print(f"    使用 {self.edit_model} 进行多图生图（{len(reference_image_paths)}张参考图，生成{n}张）...")

        # 构建 content 列表
        content = []

        # 添加参考图像
        for i, ref_path in enumerate(reference_image_paths):
            # 读取参考图像并转换为 base64
            with open(ref_path, 'rb') as f:
                image_data = f.read()
            image_base64 = base64.b64encode(image_data).decode('utf-8')

            # 获取图像格式
            img = Image.open(ref_path)
            img_format = img.format.lower() if img.format else 'jpeg'
            mime_type = f"image/{img_format}"

            content.append({"image": f"data:{mime_type};base64,{image_base64}"})

        # 添加文本提示词
        content.append({"text": prompt})

        # 构建 messages（官方格式）
        messages = [
            {
                "role": "user",
                "content": content
            }
        ]

        try:
            # 调用 MultiModalConversation API（官方方式）
            response = MultiModalConversation.call(
                model=self.edit_model,
                messages=messages,
                n=n,
                watermark=self.edit_watermark,
                negative_prompt=self.edit_negative_prompt,
                prompt_extend=self.edit_prompt_extend
            )

            if response.status_code == HTTPStatus.OK:
                images = []
                # 官方响应格式：response.output.choices[0].message.content
                for i, content in enumerate(response.output.choices[0].message.content):
                    # 下载图像（content 是字典，包含 'image' 键）
                    image_url = content['image']
                    image_data = requests.get(image_url).content
                    image = Image.open(BytesIO(image_data))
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
                        print(f"    [OK] 多图生图结果已保存: {save_path}")

                print(f"    [OK] 成功生成 {len(images)} 张图像")
                return images
            else:
                error_msg = f"DashScope API 调用失败: status_code={response.status_code}, code={response.code}, message={response.message}"
                print(f"    [FAILED] {error_msg}")
                raise RuntimeError(error_msg)

        except Exception as e:
            print(f"    [FAILED] 多图生图失败: {e}")
            raise

    def _generate_nanobanana_chat_with_multiple_references(
        self,
        prompt: str,
        reference_image_paths: List[str],
        output_path: Optional[str] = None,
        n: int = 1
    ) -> List[Image.Image]:
        """使用 Nano-Banana Edits API 进行多图生图（form-data 格式）"""
        print(f"    使用 {self.edit_model} 进行多图生图（{len(reference_image_paths)}张参考图）...")

        import mimetypes

        # v7.15: 添加重试逻辑处理 500 错误
        max_retries = 3
        retry_delay = 5.0

        for attempt in range(max_retries):
            try:
                url = f"{self.edit_base_url}/images/edits"
                edit_key = self._next_edit_api_key()

                # 准备 form-data（支持多张图片）
                files = []
                for i, ref_path in enumerate(reference_image_paths[:3]):
                    image_data, mime_type = self._prepare_reference_image(
                        ref_path,
                        max_size_mb=5.0,
                        max_dimension=2048,
                    )
                    ext = mimetypes.guess_extension(mime_type) or ".jpg"
                    files.append(
                        (
                            "image",
                            (f"reference_{i+1}{ext}", image_data, mime_type),
                        )
                    )

                data = {
                    'model': self.edit_model,
                    'prompt': prompt,
                    'response_format': 'url',
                }
                headers = {
                    'Authorization': f'Bearer {edit_key}',
                }

                with self._create_httpx_client(timeout=self.edit_timeout) as client:
                    response = client.post(url, files=files, data=data, headers=headers)
                    response.raise_for_status()
                    result = response.json()

                # 从响应中提取图像 URL
                images = []
                if result.get('data'):
                    for item in result['data']:
                        if item.get('url'):
                            images.append(self._download_image(item['url']))
                        elif item.get('b64_json'):
                            img_bytes = base64.b64decode(item['b64_json'])
                            images.append(Image.open(BytesIO(img_bytes)))

                if not images:
                    raise ValueError("API 未返回图像数据")

                # 强制裁剪到目标宽高比
                images = [self._enforce_aspect_ratio(img) for img in images]

                for i, image in enumerate(images[:n]):
                    if output_path:
                        save_path = Path(output_path) if n == 1 else Path(output_path).parent / f"{Path(output_path).stem}_{i+1}{Path(output_path).suffix}"
                        save_path.parent.mkdir(parents=True, exist_ok=True)
                        image.save(save_path)
                        print(f"    [OK] 多图生图结果已保存: {save_path}")

                return images[:n]
            except Exception as e:
                error_str = str(e)
                is_retryable = any(
                    token in error_str
                    for token in (
                        "429",
                        "500",
                        "502",
                        "503",
                        "504",
                        "422",
                        "timeout",
                        "Timeout",
                        "timed out",
                        "ReadTimeout",
                        "负载已饱和",
                    )
                )
                if is_retryable and attempt < max_retries - 1:
                    if "429" in error_str or "负载已饱和" in error_str:
                        wait_time = max(retry_delay, 10.0)
                        reason = "429/负载饱和"
                    elif "422" in error_str:
                        wait_time = max(retry_delay, 10.0)
                        reason = "422"
                    else:
                        wait_time = retry_delay
                        reason = "服务端异常/超时"
                    print(f"    ⚠️ 多图生图失败（{reason}），重试 {attempt+1}/{max_retries-1}...")
                    time.sleep(wait_time)
                    retry_delay *= 2
                    continue
                print(f"    [FAILED] 多图生图失败: {e}")
                raise

    def _generate_gemini_with_multiple_references(
        self,
        prompt: str,
        reference_image_paths: List[str],
        output_path: Optional[str] = None,
        strength: float = 0.7,
        n: int = 1
    ) -> List[Image.Image]:
        """使用 Gemini API 进行多图生图"""
        # 使用图生图配置（如果存在）
        use_model = self.edit_model if hasattr(self, 'edit_model') else self.model
        use_base_url = self.edit_base_url if hasattr(self, 'edit_base_url') else self.base_url
        use_image_size = self.edit_image_size if hasattr(self, 'edit_image_size') else self.image_size
        use_aspect_ratio = self.edit_aspect_ratio if hasattr(self, 'edit_aspect_ratio') else self.aspect_ratio

        print(f"    使用 {use_model} 进行多图生图（{len(reference_image_paths)}张参考图，生成{n}张，尺寸: {use_image_size}, 比例: {use_aspect_ratio}）...")

        # 读取所有参考图像
        reference_parts = []
        for i, image_path in enumerate(reference_image_paths):
            if not Path(image_path).exists():
                print(f"    ⚠️ 参考图片 {image_path} 不存在，跳过")
                continue

            # 预处理图片（压缩、调整尺寸、检测格式）
            image_data, mime_type = self._prepare_reference_image(image_path, max_size_mb=5.0, max_dimension=2048)

            # 添加到 parts 列表（使用 from_bytes，传入原始字节数据）
            reference_parts.append(
                self.genai_types.Part.from_bytes(
                    data=image_data,
                    mime_type=mime_type
                )
            )
            print(f"    📸 添加参考图片 {i+1}: {Path(image_path).name}")

        if not reference_parts:
            raise ValueError("没有有效的参考图片")

        images = []

        # Gemini 不支持批量生成，需要循环调用
        for i in range(n):
            if n > 1:
                print(f"    生成第 {i+1}/{n} 张图像...")

            try:
                # 构建请求内容（包含提示词和所有参考图像）
                parts = [self.genai_types.Part.from_text(text=prompt)] + reference_parts

                contents = [
                    self.genai_types.Content(
                        role="user",
                        parts=parts
                    )
                ]

                # 配置
                config = self.genai_types.GenerateContentConfig(
                    response_modalities=["IMAGE", "TEXT"],
                    image_config=self.genai_types.ImageConfig(
                        image_size=use_image_size.upper(),
                        aspect_ratio=use_aspect_ratio
                    )
                )

                # 尝试两种认证方式
                image_bytes = None
                rotated_edit_key = self._next_edit_api_key()

                try:
                    client = self.genai.Client(
                        api_key=rotated_edit_key,
                        http_options=self.genai_types.HttpOptions(
                            base_url=use_base_url or None,
                            timeout=self.timeout * 1000
                        )
                    )
                    response = client.models.generate_content(
                        model=use_model,
                        contents=contents,
                        config=config
                    )
                    image_bytes = self._extract_image_from_response(response)
                except Exception as e1:
                    print(f"    ⚠️ API Key 认证失败，尝试 Bearer Token 认证...")

                    try:
                        client = self.genai.Client(
                            vertexai=True,
                            http_options=self.genai_types.HttpOptions(
                                base_url=use_base_url,
                                timeout=self.timeout * 1000,
                                headers={"Authorization": f"Bearer {rotated_edit_key}"}
                            )
                        )
                        response = client.models.generate_content(
                            model=use_model,
                            contents=contents,
                            config=config
                        )
                        image_bytes = self._extract_image_from_response(response)
                    except Exception as e2:
                        raise Exception(f"两种认证方式都失败: API Key: {e1}, Bearer: {e2}")

                if image_bytes is None:
                    raise ValueError("模型未返回图像数据")

                # 转换为 PIL Image
                image = Image.open(io.BytesIO(image_bytes))
                # v7.10.3: 强制裁剪到目标宽高比
                image = self._enforce_aspect_ratio(image)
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

            except Exception as e:
                print(f"    ✗ 第 {i+1} 张图像生成失败: {e}")
                if n == 1:
                    raise

        return images

    def _generate_openai_with_multiple_references(
        self,
        prompt: str,
        reference_image_paths: List[str],
        output_path: Optional[str] = None,
        n: int = 1,
        max_retries: int = 5,
        retry_delay: float = 3.0
    ) -> List[Image.Image]:
        """使用代理网关 chat completions API 进行多图生图"""
        print(f"    使用 {self.model} 进行多图生图（{len(reference_image_paths)}张参考图，生成{n}张）...")

        # 构建 content：多张参考图 + 文本提示
        content = []
        for i, image_path in enumerate(reference_image_paths):
            if not Path(image_path).exists():
                print(f"    ⚠️ 参考图片 {image_path} 不存在，跳过")
                continue
            with open(image_path, 'rb') as f:
                image_base64 = base64.b64encode(f.read()).decode('utf-8')
            img = Image.open(image_path)
            mime_type = f"image/{(img.format or 'jpeg').lower()}"
            content.append({"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{image_base64}"}})
            print(f"    📸 添加参考图片 {i+1}: {Path(image_path).name}")

        if not content:
            raise ValueError("没有有效的参考图片")

        content.append({"type": "text", "text": prompt})
        messages = [{"role": "user", "content": content}]

        url = f"{self.base_url}/chat/completions"
        last_error = None
        current_delay = retry_delay

        for attempt in range(max_retries):
            try:
                if attempt > 0:
                    print(f"    🔄 重试 {attempt}/{max_retries-1}...")

                api_key = self._next_api_key()
                headers = {
                    'Authorization': f'Bearer {api_key}',
                    'Content-Type': 'application/json'
                }
                payload = {
                    "model": self.model,
                    "messages": messages,
                    "max_tokens": 4096
                }

                with self._create_httpx_client(timeout=self.timeout) as client:
                    response = client.post(url, json=payload, headers=headers)
                    response.raise_for_status()
                    result = response.json()

                images = self._extract_images_from_chat_response(result)
                if not images:
                    raise ValueError("API 未返回图像数据")

                # v7.10.3: 强制裁剪到目标宽高比
                images = [self._enforce_aspect_ratio(img) for img in images]

                for i, image in enumerate(images[:n]):
                    if output_path:
                        if n > 1:
                            path = Path(output_path)
                            save_path = path.parent / f"{path.stem}_{i+1}{path.suffix}"
                        else:
                            save_path = Path(output_path)
                        save_path.parent.mkdir(parents=True, exist_ok=True)
                        image.save(save_path)
                        print(f"    [OK] 多图生图结果已保存: {save_path}")

                return images[:n]

            except Exception as e:
                last_error = e
                error_str = str(e)
                is_retryable = any(code in error_str for code in ['429', '500', '502', '503', '504', 'timeout', 'Timeout', '负载已饱和'])

                if attempt < max_retries - 1 and is_retryable:
                    if '429' in error_str or '负载已饱和' in error_str:
                        current_delay = max(current_delay, 10.0)
                    print(f"    [WARNING] 多图生图失败: {e}")
                    print(f"    ⏳ 等待 {current_delay} 秒后重试...")
                    time.sleep(current_delay)
                    current_delay *= 2
                else:
                    print(f"    [FAILED] 多图生图失败: {e}")
                    raise
