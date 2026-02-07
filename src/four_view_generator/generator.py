"""
四视图生成器 (v6.0, v7.2 增强)
生成包含正面、左侧、右侧、背面四个视角的主体参考图
用于分层合成架构中的人物一致性参考
v7.2 新增：同时生成详细的文字描述，用于视频生成时的角色一致性
"""
from typing import Optional, TYPE_CHECKING
import yaml
from pathlib import Path
from datetime import datetime
import os

if TYPE_CHECKING:
    from ..core.subject_analyzer import SubjectAnalysis
    from ..core.style_manager import StyleManager

from ..models import FourView
from ..interfaces import IGenerator
from ..core.image_generator import ImageGenerator


class FourViewGenerator(IGenerator):
    """四视图生成器 - 正面+左侧+右侧+背面"""

    def __init__(self, config_path: Optional[str] = None):
        """
        初始化四视图生成器

        Args:
            config_path: 配置文件路径
        """
        if config_path is None:
            config_path = Path(__file__).parent.parent.parent / "config" / "config.yaml"

        self._config_path = str(config_path)

        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = yaml.safe_load(f)

        self.output_config = self.config['output']

        # 创建输出目录
        self.four_views_dir = Path(self.output_config.get('character_views_dir', 'outputs/character_views'))
        self.four_views_dir.mkdir(parents=True, exist_ok=True)

        # 初始化图像生成API客户端 (nanobanana)
        self._image_generator = ImageGenerator(self._config_path)
        print("  [OK] FourViewGenerator initialized (v6.0)")

    def generate(self, subject_description: str) -> FourView:
        """
        生成主体四视图（一张包含正面、左侧、右侧、背面的图像）

        Args:
            subject_description: 主体描述

        Returns:
            FourView对象
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        # 生成包含四个视图的单张图像
        four_view_path = self._generate_four_view_image(subject_description, timestamp)

        four_view = FourView(
            four_view_path=four_view_path,
            subject_description=subject_description
        )

        return four_view

    def generate_with_style_and_rig(
        self,
        subject_description: str,
        subject_analysis: Optional['SubjectAnalysis'] = None,
        style_manager: Optional['StyleManager'] = None,
        session_id: Optional[str] = None
    ) -> FourView:
        """
        基于智能分析生成主体四视图（v7.2 增强：同时生成详细文字描述）

        Args:
            subject_description: 主体描述
            subject_analysis: 智能分析结果（可选）
            style_manager: 风格管理器（可选）
            session_id: 会话ID（可选，用于文件命名一致性）

        Returns:
            FourView对象（包含四视图图像和详细文字描述）
        """
        # 使用 session_id 作为文件名前缀
        timestamp = session_id or datetime.now().strftime("%Y%m%d_%H%M%S")

        # 生成纯粹的四视图（不受场景风格影响）
        four_view_path = self._generate_intelligent_four_view(
            subject_description,
            subject_analysis,
            style_manager,
            timestamp
        )

        # v7.2 新增：生成详细的文字描述（用于视频生成）
        detailed_description = self._generate_detailed_description(
            subject_description,
            subject_analysis
        )

        four_view = FourView(
            four_view_path=four_view_path,
            subject_description=subject_description,
            detailed_description=detailed_description
        )

        # 直接设置为真实风格（工作流强制要求真实风格，无需 GPT 分析）
        four_view.is_anime_style = False
        four_view.style_analysis = "默认真实风格（分层合成工作流）"
        print(f"    [OK] Style: Photorealistic")
        print(f"    [OK] Generated detailed description for video consistency")

        return four_view

    def _generate_detailed_description(
        self,
        subject_description: str,
        subject_analysis: Optional['SubjectAnalysis'] = None
    ) -> str:
        """
        使用 LLM 生成详细的角色文字描述（v7.2 新增）

        这个描述将用于视频生成时保持角色一致性

        Args:
            subject_description: 原始主体描述
            subject_analysis: 智能分析结果

        Returns:
            str: 详细的角色文字描述（英文）
        """
        from openai import OpenAI

        try:
            # 初始化 OpenAI 客户端
            client = OpenAI(
                api_key=os.getenv('OPENAI_API_KEY'),
                base_url=os.getenv('OPENAI_BASE_URL', 'https://api.openai.com/v1')
            )

            # 构建提示词
            analysis_info = ""
            if subject_analysis:
                analysis_info = f"""
Subject Analysis:
- Name: {subject_analysis.subject_name}
- Type: {subject_analysis.subject_type}
- Key Features: {', '.join(subject_analysis.key_features) if subject_analysis.key_features else 'N/A'}
"""

            prompt = f"""Based on the following subject description, generate a DETAILED and SPECIFIC character description for video generation consistency.

Original Description: {subject_description}
{analysis_info}

REQUIREMENTS:
1. Output MUST be in English
2. Be EXTREMELY SPECIFIC about:
   - Ethnicity/Race (e.g., "East Asian", "Caucasian", "African American", "South Asian", "Hispanic/Latino")
   - Exact skin tone (e.g., "fair skin", "olive complexion", "dark brown skin")
   - Hair: color, length, style, texture (e.g., "short black straight hair", "long wavy auburn hair")
   - Face: shape, notable features (e.g., "oval face with high cheekbones", "round face with dimples")
   - Body type: height, build (e.g., "tall and athletic", "petite and slender", "medium height, stocky build")
   - Age appearance (e.g., "appears to be in early 30s", "elderly, around 70 years old")
   - Clothing: specific items, colors, materials (e.g., "navy blue wool suit with white dress shirt")
   - Distinctive features: scars, tattoos, accessories, glasses, jewelry

3. Format: Write as a single paragraph, 80-150 words
4. Purpose: This description will be used in EVERY video generation prompt to maintain character consistency across all shots

CRITICAL: Be specific enough that the same character can be recreated consistently. Avoid vague terms like "attractive" or "normal" - use concrete descriptors.

Output the description only, no explanations:"""

            response = client.chat.completions.create(
                model="gpt-4o-mini",  # 使用快速模型
                messages=[{"role": "user", "content": prompt}],
                max_tokens=300,
                temperature=0.3
            )

            detailed_desc = response.choices[0].message.content.strip()
            print(f"    [OK] Generated detailed character description ({len(detailed_desc)} chars)")
            return detailed_desc

        except Exception as e:
            print(f"    [WARN] Failed to generate detailed description: {e}")
            # 回退：返回原始描述
            return subject_description

    def _generate_four_view_image(self, subject_description: str, timestamp: str) -> str:
        """
        生成包含四个视图的单张图像

        Args:
            subject_description: 主体描述
            timestamp: 时间戳

        Returns:
            图像文件路径
        """
        image_filename = f"{timestamp}_subject_four_views.png"
        image_path = self.four_views_dir / image_filename

        # 构建四视图提示词
        prompt = self._build_four_view_prompt(subject_description)

        # 使用 nanobanana API 生成四视图
        try:
            self._image_generator.generate(prompt, str(image_path))
            print(f"    [OK] Generated four views: {image_filename}")
        except Exception as e:
            print(f"    [FAILED] Four view generation failed: {e}")
            image_path.touch()  # 创建占位文件

        return str(image_path)

    def _build_four_view_prompt(self, subject_description: str, style_manager: Optional['StyleManager'] = None) -> str:
        """
        构建四视图生成提示词

        布局：左侧视图 | 正面视图 | 右侧视图 | 背面视图

        Args:
            subject_description: 主体描述
            style_manager: 风格管理器（可选）

        Returns:
            结构化提示词
        """
        # 获取风格强制要求
        style_enforcement_text = ""
        if style_manager:
            style_enforcement_text = style_manager.get_style_enforcement_text()

        # 构建纯粹的四视图提示词
        prompt = f"""
⚠️⚠️⚠️ CRITICAL LANGUAGE REQUIREMENT ⚠️⚠️⚠️

YOU MUST RESPOND IN ENGLISH ONLY.
- ALL content MUST be in English
- ALL descriptions MUST be in English
- This is NON-NEGOTIABLE for video generation compatibility

═══════════════════════════════════════════════════════════════
⚠️ MANDATORY STYLE: PHOTOREALISTIC ONLY
═══════════════════════════════════════════════════════════════

This workflow REQUIRES photorealistic style. DO NOT use:
❌ Anime, manga, cartoon, or illustrated styles
❌ Stylized, cel-shaded, or 2D animation aesthetics
❌ Exaggerated proportions or anime-style features

REQUIRED: Realistic human proportions, natural skin textures,
photographic lighting, cinema-quality rendering.

{style_enforcement_text}

═══════════════════════════════════════════════════════════════

Generate a PURE CHARACTER REFERENCE SHEET with FOUR VIEWS.

[Character Description]: {subject_description}

═══════════════════════════════════════════════════════════════
LAYOUT: FOUR VIEWS IN ONE IMAGE (Horizontal Arrangement)
═══════════════════════════════════════════════════════════════

[View Arrangement - LEFT to RIGHT]:
1. LEFT SECTION: Left side view (profile facing left)
2. CENTER-LEFT: Front view (facing forward)
3. CENTER-RIGHT: Right side view (profile facing right)
4. RIGHT SECTION: Back view (facing away)

═══════════════════════════════════════════════════════════════
MANDATORY REQUIREMENTS
═══════════════════════════════════════════════════════════════

✓ PHOTOREALISTIC style - like a real photograph
✓ Same character in all FOUR views
✓ Pure white background (#FFFFFF)
✓ Neutral, even lighting - like a photography studio
✓ Clear details visible from all angles
✓ Professional reference quality
✓ Consistent proportions across all views
✓ Same clothing, accessories, and features in all views

═══════════════════════════════════════════════════════════════
WHAT TO EXCLUDE (MANDATORY)
═══════════════════════════════════════════════════════════════

❌ NO anime, cartoon, or illustrated styles
❌ NO environment elements or background scenery
❌ NO artistic styling or mood effects
❌ NO action poses (neutral standing pose only)
❌ NO multiple different characters
❌ NO camera effects or film grain

═══════════════════════════════════════════════════════════════
TECHNICAL SPECIFICATIONS
═══════════════════════════════════════════════════════════════

- Aspect Ratio: 16:9 or 4:1 (wide format for four views)
- Quality: High resolution, clear details
- Style: PHOTOREALISTIC character reference sheet
- Background: Pure white, clean
- Pose: Neutral standing pose, arms slightly away from body
- Purpose: Visual reference for consistent character appearance in video production

═══════════════════════════════════════════════════════════════

OUTPUT: A single PHOTOREALISTIC image containing FOUR views of the SAME character on a pure white background:
[Left Side] | [Front] | [Right Side] | [Back]

This reference sheet will be used for character-only image generation in a compositing workflow.
"""
        return prompt.strip()

    def _generate_intelligent_four_view(
        self,
        subject_description: str,
        subject_analysis: Optional['SubjectAnalysis'],
        style_manager: Optional['StyleManager'],
        timestamp: str
    ) -> str:
        """
        生成纯粹的主体四视图 - 只关注主体本身

        Args:
            subject_description: 主体描述
            subject_analysis: 智能分析结果
            style_manager: 风格管理器
            timestamp: 时间戳

        Returns:
            图像文件路径
        """
        image_filename = f"{timestamp}_pure_subject_four_views.png"
        image_path = self.four_views_dir / image_filename

        # 构建纯粹的四视图提示词
        if subject_analysis:
            prompt = self._build_intelligent_four_view_prompt(
                subject_description, subject_analysis, style_manager
            )
        else:
            # 回退到简单的四视图提示词
            prompt = self._build_four_view_prompt(subject_description, style_manager)

        try:
            # 不使用图生图，直接生成纯粹的角色参考
            print(f"    Generating pure subject four views (not affected by scene style)...")
            self._image_generator.generate(prompt, str(image_path))
            print(f"    [OK] Generated pure subject four views: {image_filename}")

        except Exception as e:
            print(f"    [FAILED] Four view generation failed: {e}")
            # 创建占位文件
            image_path.touch()

        return str(image_path)

    def _build_intelligent_four_view_prompt(
        self,
        subject_description: str,
        subject_analysis: 'SubjectAnalysis',
        style_manager: Optional['StyleManager'] = None
    ) -> str:
        """
        构建智能四视图提示词 - 基于主体分析结果

        Args:
            subject_description: 主体描述
            subject_analysis: 智能分析结果
            style_manager: 风格管理器（可选）

        Returns:
            纯粹的四视图提示词
        """
        # 提取关键物品信息
        key_props = self._extract_key_props(subject_description, subject_analysis)

        # 获取风格强制要求
        style_enforcement_text = ""
        if style_manager:
            style_enforcement_text = style_manager.get_style_enforcement_text()

        # 构建纯粹的四视图提示词
        prompt = f"""
⚠️⚠️⚠️ CRITICAL LANGUAGE REQUIREMENT ⚠️⚠️⚠️

YOU MUST RESPOND IN ENGLISH ONLY.
- ALL content MUST be in English
- ALL descriptions MUST be in English
- This is NON-NEGOTIABLE for video generation compatibility

═══════════════════════════════════════════════════════════════
⚠️ MANDATORY STYLE: PHOTOREALISTIC ONLY
═══════════════════════════════════════════════════════════════

This workflow REQUIRES photorealistic style. DO NOT use:
❌ Anime, manga, cartoon, or illustrated styles
❌ Stylized, cel-shaded, or 2D animation aesthetics
❌ Exaggerated proportions or anime-style features

REQUIRED: Realistic human proportions, natural skin textures,
photographic lighting, cinema-quality rendering.

{style_enforcement_text}

═══════════════════════════════════════════════════════════════

Generate a PURE CHARACTER REFERENCE SHEET with FOUR VIEWS - Focus ONLY on the character itself.

═══════════════════════════════════════════════════════════════
SUBJECT INFORMATION
═══════════════════════════════════════════════════════════════

[Subject]: {subject_analysis.subject_name}
[Type]: {subject_analysis.subject_type}
[Description]: {subject_description}

[Key Features]: {', '.join(subject_analysis.key_features) if subject_analysis.key_features else 'See description'}

{key_props}

═══════════════════════════════════════════════════════════════
LAYOUT: FOUR VIEWS IN ONE IMAGE
═══════════════════════════════════════════════════════════════

[Format]: Professional PHOTOREALISTIC character reference sheet with FOUR VIEWS in one image
[View Arrangement - LEFT to RIGHT]:
1. LEFT: Left side view (profile facing left)
2. CENTER-LEFT: Front view (facing forward)
3. CENTER-RIGHT: Right side view (profile facing right)
4. RIGHT: Back view (facing away)

[Background]: PURE WHITE background, absolutely NO environment elements
[Lighting]: Neutral, even lighting - like a photography studio reference
[Style]: PHOTOREALISTIC - like a real photograph, NOT illustrated

═══════════════════════════════════════════════════════════════
WHAT TO INCLUDE (MANDATORY)
═══════════════════════════════════════════════════════════════

✓ PHOTOREALISTIC rendering - like a real photograph
✓ Character's physical appearance (face, body, proportions)
✓ Character's clothing and accessories
✓ Character's hair style and color
✓ Key props the character is holding or wearing
✓ Clear, consistent details across all FOUR views
✓ Same character in all four views
✓ Neutral standing pose

═══════════════════════════════════════════════════════════════
WHAT TO EXCLUDE (MANDATORY)
═══════════════════════════════════════════════════════════════

❌ NO anime, cartoon, manga, or illustrated styles
❌ NO environment or background scenery
❌ NO mood lighting or atmospheric effects
❌ NO camera effects or film grain
❌ NO artistic interpretation or stylization
❌ NO multiple different characters
❌ NO scene composition or storytelling elements
❌ NO action poses (neutral standing only)

═══════════════════════════════════════════════════════════════
CONSISTENCY REQUIREMENTS
═══════════════════════════════════════════════════════════════

- Same character design across all FOUR views
- Same clothing and accessories in all views
- Same proportions and body type
- Same hair style and color
- Same key props (if any)
- Consistent lighting and clarity

═══════════════════════════════════════════════════════════════
TECHNICAL SPECIFICATIONS
═══════════════════════════════════════════════════════════════

- Aspect Ratio: 16:9 or 4:1 (wide format for four views)
- Quality: High resolution, clear details
- Style: PHOTOREALISTIC character reference sheet
- Background: Pure white, clean
- Purpose: Visual reference for consistent character appearance in compositing workflow

OUTPUT: A single PHOTOREALISTIC image containing FOUR views of the SAME character on a pure white background:
[Left Side] | [Front] | [Right Side] | [Back]
"""

        return prompt.strip()

    def _extract_key_props(self, subject_description: str, subject_analysis: 'SubjectAnalysis') -> str:
        """
        从描述中提取关键物品信息

        Args:
            subject_description: 主体描述
            subject_analysis: 智能分析结果

        Returns:
            关键物品描述文本
        """
        # 常见的关键物品关键词
        prop_keywords = [
            '拿着', '持有', '携带', '佩戴', '手持', '背着',
            'holding', 'carrying', 'wearing', 'with', 'has'
        ]

        # 检查描述中是否包含物品信息
        has_props = any(keyword in subject_description.lower() for keyword in prop_keywords)

        if has_props:
            return """
[Key Props]: Character is shown with their key items/props as described
- Props should be clearly visible and consistent across all FOUR views
- Props are part of the character reference, not separate objects
- Show how the character holds or wears these items
"""
        else:
            return "[Key Props]: No specific props mentioned"

    def _analyze_style_with_gpt(self, image_path: str) -> tuple:
        """
        使用GPT-4V分析四视图是否为动漫风格

        Args:
            image_path: 四视图图片路径

        Returns:
            tuple[bool, str]: (是否为动漫风格, 分析说明)
        """
        from pathlib import Path
        import base64
        from openai import OpenAI
        import os

        # 检查文件是否存在
        if not Path(image_path).exists():
            print(f"    [WARNING] Image file not found, skipping style analysis")
            return False, "图片文件不存在，默认为真实风格"

        try:
            # 读取图片并转换为base64
            with open(image_path, 'rb') as f:
                image_data = base64.b64encode(f.read()).decode('utf-8')

            # 初始化OpenAI客户端（使用GPT-4V）
            client = OpenAI(
                api_key=os.getenv('OPENAI_API_KEY'),
                base_url=os.getenv('OPENAI_BASE_URL', 'https://api.openai.com/v1')
            )

            # 构建分析提示词
            prompt = """
Analyze this character reference sheet and determine if it uses an ANIME/MANGA style or PHOTOREALISTIC style.

ANIME/MANGA STYLE indicators:
- Large, expressive eyes with highlights
- Simplified facial features
- Cel-shaded or flat coloring
- Thick outlines or line art
- Stylized proportions (e.g., large head, small body)
- 2D illustration aesthetic
- Manga/anime character design conventions

PHOTOREALISTIC STYLE indicators:
- Natural human proportions and anatomy
- Realistic skin textures and details
- Natural lighting and shadows
- Photography-like rendering
- Authentic materials and surfaces
- 3D or real-world aesthetic

Please respond in JSON format:
{
    "is_anime_style": true/false,
    "confidence": 0.0-1.0,
    "reasoning": "brief explanation of your analysis"
}

Be strict: if there are ANY anime/manga characteristics, mark it as anime style.
"""

            # 调用GPT-5.2（支持视觉）
            response = client.chat.completions.create(
                model="gpt-5.2",
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/png;base64,{image_data}"
                                }
                            }
                        ]
                    }
                ],
                max_tokens=300,
                temperature=0.1
            )

            # 解析响应
            import json
            result_text = response.choices[0].message.content.strip()

            # 尝试提取JSON
            if "```json" in result_text:
                result_text = result_text.split("```json")[1].split("```")[0].strip()
            elif "```" in result_text:
                result_text = result_text.split("```")[1].split("```")[0].strip()

            result = json.loads(result_text)

            is_anime = result.get('is_anime_style', False)
            confidence = result.get('confidence', 0.0)
            reasoning = result.get('reasoning', 'No reasoning provided')

            analysis = f"置信度: {confidence:.2f} - {reasoning}"

            return is_anime, analysis

        except Exception as e:
            print(f"    [WARNING] GPT style analysis failed: {e}")
            # 失败时默认为真实风格（保守策略）
            return False, f"分析失败，默认为真实风格: {str(e)}"
