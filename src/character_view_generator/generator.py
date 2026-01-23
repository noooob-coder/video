"""
角色三视图生成器
在剧本生成阶段，当检测到主体角色时生成三视图
现在支持智能主体分析，可以生成各种类型主体的参考视图
"""
from typing import Optional, TYPE_CHECKING
import yaml
from pathlib import Path
from datetime import datetime

if TYPE_CHECKING:
    from ..models import MoodBoard, CameraRigConfig
    from ..core.subject_analyzer import SubjectAnalysis

from ..models import CharacterView
from ..interfaces import IGenerator
from ..core.prompt_builder import StructuredPromptBuilder, ImageGenerationParams
from ..core.image_generator import ImageGenerator


class CharacterViewGenerator(IGenerator):
    """角色三视图生成器"""

    def __init__(self, config_path: Optional[str] = None):
        """
        初始化三视图生成器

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
        self.character_views_dir = Path(self.output_config.get('character_views_dir', 'outputs/character_views'))
        self.character_views_dir.mkdir(parents=True, exist_ok=True)

        # 初始化图像生成API客户端 (nanobanana)
        self._image_generator = ImageGenerator(self._config_path)
        print("  ✓ 角色三视图生成器初始化完成 (使用 nanobanana API)")

    def generate(self, character_description: str) -> CharacterView:
        """
        生成角色三视图（一张包含正面、侧面、背面的图像）

        Args:
            character_description: 角色描述

        Returns:
            CharacterView对象
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # 生成包含三个视图的单张图像
        character_view_path = self._generate_three_view_image(character_description, timestamp)

        character_view = CharacterView(
            character_view_path=character_view_path,
            character_description=character_description
        )

        return character_view

    def generate_with_style_and_rig(
        self, 
        subject_description: str, 
        mood_board: 'MoodBoard',
        subject_analysis: Optional['SubjectAnalysis'] = None,
        camera_rig: Optional['CameraRigConfig'] = None
    ) -> CharacterView:
        """
        基于情绪板风格、智能分析和摄影器材生成主体参考视图

        Args:
            subject_description: 主体描述
            mood_board: 情绪板（提供风格指导）
            subject_analysis: 智能分析结果（可选）
            camera_rig: 摄影器材配置（可选）

        Returns:
            CharacterView对象（实际可以是任何主体的参考视图）
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # 生成包含多个视图的单张图像（融合情绪板风格、智能分析和器材参数）
        subject_view_path = self._generate_intelligent_subject_view_with_rig(
            subject_description, 
            mood_board, 
            subject_analysis,
            camera_rig,
            timestamp
        )

        character_view = CharacterView(
            character_view_path=subject_view_path,
            character_description=subject_description
        )

        return character_view

    def generate_with_style(
        self, 
        subject_description: str, 
        mood_board: 'MoodBoard',
        subject_analysis: Optional['SubjectAnalysis'] = None
    ) -> CharacterView:
        """
        基于情绪板风格和智能分析生成主体参考视图（向后兼容）

        Args:
            subject_description: 主体描述
            mood_board: 情绪板（提供风格指导）
            subject_analysis: 智能分析结果（可选）

        Returns:
            CharacterView对象（实际可以是任何主体的参考视图）
        """
        return self.generate_with_style_and_rig(
            subject_description, mood_board, subject_analysis, None
        )

    def _generate_three_view_image(self, character_description: str, timestamp: str) -> str:
        """
        生成包含三个视图的单张图像

        Args:
            character_description: 角色描述
            timestamp: 时间戳

        Returns:
            图像文件路径
        """
        image_filename = f"{timestamp}_character_three_views.png"
        image_path = self.character_views_dir / image_filename
        
        # 构建三视图提示词
        prompt = self._build_three_view_prompt(character_description)
        
        # 使用 nanobanana API 生成三视图
        try:
            self._image_generator.generate(prompt, str(image_path))
            print(f"    ✓ 生成角色三视图: {image_filename}")
        except Exception as e:
            print(f"    ✗ 生成角色三视图失败: {e}")
            image_path.touch()  # 创建占位文件
        
        return str(image_path)

    def _build_three_view_prompt(self, character_description: str) -> str:
        """
        构建三视图生成提示词

        Args:
            character_description: 角色描述

        Returns:
            结构化提示词
        """
        prompt = f"""
[Character Description]: {character_description}
[Layout]: Character reference sheet with three views in one image
[View Arrangement]: Front view (center), side view (left), back view (right) of the same character
[Style]: Clean character design sheet, consistent lighting, professional reference quality
[Background]: Pure white background, no distractions
[Consistency]: Same character in all three views, consistent proportions, same clothing and features
[Technical]: High resolution, clear details, animation/game reference sheet style

Character turnaround sheet showing:
- Front view: character facing forward, full body, clear facial features
- Side view: character in profile, same pose and proportions  
- Back view: character facing away, showing back details

Style: character design sheet, reference turnaround, clean background, consistent style, professional quality
Quality: Animation reference sheet, game character concept art, clear and detailed

Technical Parameters:
- aspect_ratio: 16:9 or 3:1 (wide format for three views)
- style_tags: character sheet, turnaround, reference design, clean background, consistent style
- negative: multiple characters, inconsistent design, cluttered background, blurry details, different clothing
"""
        return prompt.strip()

    def _generate_styled_three_view_image(
        self, 
        character_description: str, 
        mood_board: 'MoodBoard', 
        timestamp: str
    ) -> str:
        """
        生成融合情绪板风格的三视图（支持图生图）

        Args:
            character_description: 角色描述
            mood_board: 情绪板（包含图片路径）
            timestamp: 时间戳

        Returns:
            图像文件路径
        """
        image_filename = f"{timestamp}_character_three_views_styled.png"
        image_path = self.character_views_dir / image_filename
        
        # 构建融合情绪板风格的三视图提示词
        prompt = self._build_styled_three_view_prompt(character_description, mood_board)
        
        try:
            # 检查情绪板是否有图片路径，优先使用图生图
            if (hasattr(mood_board, 'mood_board_path') and 
                mood_board.mood_board_path and 
                Path(mood_board.mood_board_path).exists()):
                
                print(f"    🎨 使用情绪板图片生成风格化三视图（图生图）...")
                # 使用图生图功能，基于情绪板图片生成三视图
                images = self._image_generator.generate_with_reference(
                    prompt=prompt,
                    reference_image_path=mood_board.mood_board_path,
                    output_path=str(image_path),
                    n=1
                )
                # 验证生成结果
                if not images or len(images) == 0:
                    raise ValueError("角色三视图生成失败，返回空结果")
                print(f"    ✓ 基于情绪板图片生成风格统一的角色三视图: {image_filename}")
            else:
                print(f"    📝 情绪板图片不存在，使用纯文本生成三视图...")
                # 回退到纯文本生成
                self._image_generator.generate(prompt, str(image_path))
                print(f"    ✓ 纯文本生成风格统一的角色三视图: {image_filename}")
                
        except Exception as e:
            print(f"    ❌ 生成风格统一的角色三视图失败: {e}")
            # 创建占位文件
            image_path.touch()
        
        return str(image_path)

    def _build_styled_three_view_prompt(
        self, 
        character_description: str, 
        mood_board: 'MoodBoard'
    ) -> str:
        """
        构建融合情绪板风格的三视图提示词 - 严格遵循情绪板指导

        Args:
            character_description: 角色描述
            mood_board: 情绪板

        Returns:
            结构化提示词
        """
        # 提取情绪板的风格元素
        color_palette = ", ".join(mood_board.color_palette) if mood_board.color_palette else "harmonious colors"
        style_keywords = ", ".join(mood_board.style_keywords) if mood_board.style_keywords else "cinematic"
        
        prompt = f"""
CRITICAL: Generate character reference sheet based on the provided reference image style and mood board guide.

[Reference Image Integration - MANDATORY]:
- Use the provided reference image as the primary style guide
- Extract and apply the visual style, colors, lighting, and artistic approach from the reference
- Maintain consistency with the reference image's aesthetic

[Character Description]: {character_description}
[Mood Board Style Integration]:
- Color Palette: {color_palette}
- Visual Style Guide: {mood_board.visual_style_guide}
- Lighting Style: {mood_board.lighting_style}
- Texture Style: {mood_board.texture_style}
- Style Keywords: {style_keywords}

[Layout]: Character reference sheet with three views in one image
[View Arrangement]: Front view (center), side view (left), back view (right) of the same character
[Style Requirements - MUST FOLLOW REFERENCE IMAGE]:
- Apply EXACT color palette from reference image and mood board: {color_palette}
- Follow lighting style from reference: {mood_board.lighting_style}
- Use texture approach from reference: {mood_board.texture_style}
- Maintain visual style from reference: {mood_board.visual_style_guide}
- Incorporate mood from reference: {style_keywords}

Character turnaround sheet showing the same character in three poses with STRICT reference image consistency:
- Front view: character facing forward, full body, clear facial features, reference image colors
- Side view: character in profile, same pose and proportions, consistent lighting style from reference
- Back view: character facing away, showing back details, texture style maintained from reference

MANDATORY Reference Image Integration:
- Color Harmony: Use colors that match the reference image and mood board palette: {color_palette}
- Lighting Direction: Follow the reference image lighting style: {mood_board.lighting_style}
- Surface Treatment: Apply reference image texture style: {mood_board.texture_style}
- Overall Aesthetic: Maintain reference image visual guide: {mood_board.visual_style_guide}
- Emotional Tone: Reflect reference image mood keywords: {style_keywords}

Background: Clean white background, professional character sheet
Quality: High-resolution reference sheet, animation/game concept art quality
Consistency: Same character design across all three views, UNIFIED reference image style

Technical Parameters:
- aspect_ratio: 16:9 (wide format for three views)
- style_tags: character sheet, turnaround, reference design, {style_keywords}, reference image faithful, professional quality
- negative: ignoring reference image, inconsistent colors, conflicting styles, multiple different characters, cluttered background

CRITICAL: Every visual element must be consistent with and derived from the reference image's established style language while incorporating the mood board elements.
"""
        return prompt.strip()

    def detect_main_character(self, script_content: str) -> Optional[str]:
        """
        Detect if the script contains main characters

        Args:
            script_content: Script content

        Returns:
            Character description (if detected) or None
        """
        # TODO: Implement smarter character detection logic
        # Can use NLP techniques to detect people, animals, etc.
        
        # Simple keyword detection example
        character_keywords = [
            "character", "person", "protagonist", "girl", "boy", "cat", "dog", 
            "robot", "princess", "prince", "elderly", "child", "woman", "man"
        ]
        
        for keyword in character_keywords:
            if keyword in script_content.lower():
                # Simple logic to extract character description
                return f"The {keyword} in the script"
                
        return None

    def _generate_styled_subject_view_image(
        self, 
        subject_description: str, 
        mood_board: 'MoodBoard', 
        timestamp: str
    ) -> str:
        """
        生成融合情绪板风格的主体参考视图

        Args:
            subject_description: 主体描述
            mood_board: 情绪板
            timestamp: 时间戳

        Returns:
            图像文件路径
        """
        image_filename = f"{timestamp}_subject_reference_views.png"
        image_path = self.character_views_dir / image_filename
        
        # 构建融合风格的主体参考视图提示词
        prompt = self._build_styled_subject_view_prompt(subject_description, mood_board)
        
        # 使用 nanobanana API 生成参考视图
        try:
            self._image_generator.generate(prompt, str(image_path))
            print(f"    ✓ 生成主体参考视图: {image_filename}")
        except Exception as e:
            print(f"    ✗ 生成主体参考视图失败: {e}")
            image_path.touch()  # 创建占位文件
        
        return str(image_path)

    def _build_styled_subject_view_prompt(self, subject_description: str, mood_board: 'MoodBoard') -> str:
        """
        构建融合情绪板风格的主体参考视图提示词 - 严格遵循情绪板

        Args:
            subject_description: 主体描述
            mood_board: 情绪板

        Returns:
            结构化提示词
        """
        # 基础主体信息
        base_prompt = f"CRITICAL: Generate subject reference sheet strictly based on the provided mood board style guide.\n\n"
        base_prompt += f"[Subject Description]: {subject_description}"
        
        # 情绪板风格融合 - 强制要求
        color_palette = ", ".join(mood_board.color_palette) if mood_board.color_palette else "harmonious colors"
        style_keywords = ", ".join(mood_board.style_keywords) if mood_board.style_keywords else "cinematic"
        
        mood_board_integration = f"""
[Mood Board Integration - MANDATORY]:
- Color Palette: {color_palette}
- Visual Style Guide: {mood_board.visual_style_guide}
- Lighting Style: {mood_board.lighting_style}
- Texture Style: {mood_board.texture_style}
- Style Keywords: {style_keywords}

[Style Requirements - MUST FOLLOW]:
- Apply EXACT color palette: {color_palette}
- Follow lighting approach: {mood_board.lighting_style}
- Use texture treatment: {mood_board.texture_style}
- Maintain visual consistency: {mood_board.visual_style_guide}
- Reflect emotional tone: {style_keywords}
"""
        
        # 判断主体类型并构建相应的视图布局
        subject_lower = subject_description.lower()
        
        if any(word in subject_lower for word in ['角色', '人', 'character', 'person', 'man', 'woman']):
            # 角色类型：三视图布局
            layout_prompt = """
[Layout]: Character reference sheet with multiple views in one image
[View Arrangement]: Front view (center), side view (left), back view (right) of the same character
[Consistency]: Same character in all views, consistent proportions, same clothing and features, STRICT mood board styling
"""
        elif any(word in subject_lower for word in ['星球', '建筑', 'planet', 'building', 'location']):
            # 地点类型：多角度视图
            layout_prompt = """
[Layout]: Location reference sheet with multiple perspectives in one image
[View Arrangement]: Main view (center), aerial view (top-left), detail view (bottom-right)
[Consistency]: Same location from different angles, consistent architecture and environment, mood board atmosphere
"""
        elif any(word in subject_lower for word in ['机器', '物体', '武器', 'robot', 'object', 'weapon', 'vehicle']):
            # 物体类型：多角度技术图
            layout_prompt = """
[Layout]: Object reference sheet with technical views in one image
[View Arrangement]: Front view (center), side view (left), top view (right), detail view (bottom)
[Consistency]: Same object from different angles, consistent design and materials, mood board aesthetics
"""
        else:
            # 默认：通用多视图
            layout_prompt = """
[Layout]: Subject reference sheet with multiple views in one image
[View Arrangement]: Main view (center), alternative angles (sides)
[Consistency]: Same subject from different perspectives, consistent features, mood board style adherence
"""
        
        prompt = f"""
{base_prompt}

{mood_board_integration}

{layout_prompt}

[Technical Requirements]:
- High resolution reference quality
- Clean, professional reference sheet style with mood board integration
- Consistent lighting across all views following mood board specifications
- Clear details and distinctive features with mood board aesthetics
- Pure white background, no distractions
- Animation/game reference sheet quality with style consistency

MANDATORY Style Integration:
- Color Harmony: Use ONLY colors from mood board palette: {color_palette}
- Lighting Direction: Follow mood board lighting style: {mood_board.lighting_style}
- Surface Treatment: Apply mood board texture style: {mood_board.texture_style}
- Visual Language: Maintain mood board visual guide: {mood_board.visual_style_guide}
- Emotional Resonance: Reflect mood board keywords: {style_keywords}

Subject reference sheet showing multiple views with STRICT mood board style consistency.

Technical Parameters:
- style_tags: reference sheet, mood board faithful, {style_keywords}, professional quality
- negative: ignoring mood board, inconsistent colors, conflicting styles, style deviation, background distractions
"""
        
        return prompt.strip()
    def _generate_intelligent_subject_view_with_rig(
        self, 
        subject_description: str, 
        mood_board: 'MoodBoard',
        subject_analysis: Optional['SubjectAnalysis'],
        camera_rig: Optional['CameraRigConfig'],
        timestamp: str
    ) -> str:
        """
        基于智能分析、情绪板图片和摄影器材生成主体参考视图（支持图生图）

        Args:
            subject_description: 主体描述
            mood_board: 情绪板（包含图片路径）
            subject_analysis: 智能分析结果
            camera_rig: 摄影器材配置
            timestamp: 时间戳

        Returns:
            图像文件路径
        """
        image_filename = f"{timestamp}_intelligent_subject_views_with_rig.png"
        image_path = self.character_views_dir / image_filename
        
        # 构建包含器材参数的提示词
        if subject_analysis:
            prompt = self._build_intelligent_subject_prompt_with_rig(
                subject_description, mood_board, subject_analysis, camera_rig
            )
        else:
            # 回退到原有方法
            prompt = self._build_styled_subject_view_prompt(subject_description, mood_board)
        
        try:
            # 检查情绪板是否有图片路径，优先使用图生图
            if (hasattr(mood_board, 'mood_board_path') and 
                mood_board.mood_board_path and 
                Path(mood_board.mood_board_path).exists()):
                
                print(f"    🎨 使用情绪板图片生成三视图（图生图 + 器材参数）...")
                # 使用图生图功能，基于情绪板图片生成三视图
                images = self._image_generator.generate_with_reference(
                    prompt=prompt,
                    reference_image_path=mood_board.mood_board_path,
                    output_path=str(image_path),
                    n=1
                )
                # 验证生成结果
                if not images or len(images) == 0:
                    raise ValueError("智能主体参考视图生成失败，返回空结果")
                print(f"    ✓ 基于情绪板图片生成智能主体参考视图（包含器材参数）: {image_filename}")
            else:
                print(f"    📝 情绪板图片不存在，使用纯文本生成三视图（包含器材参数）...")
                # 回退到纯文本生成
                self._image_generator.generate(prompt, str(image_path))
                print(f"    ✓ 纯文本生成智能主体参考视图（包含器材参数）: {image_filename}")
                
        except Exception as e:
            print(f"    ❌ 生成智能主体参考视图失败: {e}")
            # 创建占位文件
            image_path.touch()
        
        return str(image_path)
    
    def _build_intelligent_subject_prompt_with_rig(
        self, 
        subject_description: str, 
        mood_board: 'MoodBoard',
        subject_analysis: 'SubjectAnalysis',
        camera_rig: Optional['CameraRigConfig']
    ) -> str:
        """
        基于智能分析和摄影器材构建主体参考视图提示词

        Args:
            subject_description: 主体描述
            mood_board: 情绪板
            subject_analysis: 智能分析结果
            camera_rig: 摄影器材配置

        Returns:
            结构化提示词（包含器材参数）
        """
        # 获取基础提示词
        base_prompt = self._build_intelligent_subject_prompt(
            subject_description, mood_board, subject_analysis
        )
        
        # 如果有器材配置，添加器材参数
        if camera_rig:
            camera_rig_section = f"""

[CAMERA RIG SPECIFICATIONS - MANDATORY]:
This reference sheet must be shot with the following professional camera equipment:
- Camera: {camera_rig.camera}
- Lens: {', '.join(camera_rig.lens)}
- Aspect Ratio: {camera_rig.aspect_ratio}
"""
            if camera_rig.film_stock:
                camera_rig_section += f"- Film Stock: {camera_rig.film_stock}\n"
            if camera_rig.focal_length:
                camera_rig_section += f"- Focal Length: {camera_rig.focal_length}\n"
            if camera_rig.aperture:
                camera_rig_section += f"- Aperture: {camera_rig.aperture}\n"
            if camera_rig.shutter:
                camera_rig_section += f"- Shutter: {camera_rig.shutter}\n"
            if camera_rig.texture:
                camera_rig_section += f"- Texture: {', '.join(camera_rig.texture)}\n"
            
            camera_rig_section += f"""
[CAMERA RIG ADHERENCE REQUIREMENTS]:
- MUST simulate the exact optical characteristics of {camera_rig.camera}
- Replicate the depth of field and bokeh of the specified lens
- Match the film grain and color science of the camera system
- Maintain the specified aspect ratio: {camera_rig.aspect_ratio}
- Apply lens-appropriate distortion and perspective
- Simulate the dynamic range and color response of the camera
"""
            
            # 在技术要求之前插入器材参数
            base_prompt = base_prompt.replace(
                "[Technical Requirements]:",
                camera_rig_section + "\n[Technical Requirements]:"
            )
            
            # 更新技术参数标签
            if "style_tags:" in base_prompt:
                base_prompt = base_prompt.replace(
                    "style_tags:",
                    f"style_tags: shot with {camera_rig.camera}, {camera_rig.lens[0] if camera_rig.lens else 'professional lens'},"
                )
        
        return base_prompt
    
    def _generate_intelligent_subject_view_image(
        self, 
        subject_description: str, 
        mood_board: 'MoodBoard',
        subject_analysis: Optional['SubjectAnalysis'],
        timestamp: str
    ) -> str:
        """
        基于智能分析和情绪板图片生成主体参考视图（向后兼容，不包含器材参数）
        """
        return self._generate_intelligent_subject_view_with_rig(
            subject_description, mood_board, subject_analysis, None, timestamp
        )

    def _build_intelligent_subject_prompt(
        self, 
        subject_description: str, 
        mood_board: 'MoodBoard',
        subject_analysis: 'SubjectAnalysis'
    ) -> str:
        """
        基于智能分析构建主体参考视图提示词 - 强调真实感和摄影级别质量

        Args:
            subject_description: 主体描述
            mood_board: 情绪板
            subject_analysis: 智能分析结果

        Returns:
            结构化提示词（强调真实感）
        """
        # 根据主体类型确定真实感描述
        subject_type_realistic = self._get_realistic_type_description(subject_analysis.subject_type)
        
        # 增强描述的真实感
        realistic_description = self._enhance_realistic_description(
            subject_analysis.visual_description, 
            subject_analysis.subject_type
        )
        
        # 基础主体信息 - 强调真实性
        base_prompt = f"""
CRITICAL: Generate subject reference sheet strictly based on the provided mood board style guide.

[Subject]: {subject_analysis.subject_name}
[Type]: {subject_type_realistic}
[Description]: {realistic_description}
"""
        
        # 关键特征 - 强调生物学/物理准确性
        if subject_analysis.key_features:
            base_prompt += f"\n[Key Features]: {', '.join(subject_analysis.key_features)}, biologically/physically accurate"
        
        # **新增：主要背景要求**
        base_prompt += f"""

[BACKGROUND REQUIREMENT - MANDATORY]:
The reference sheet MUST include the main background/environment from the story:
- Show the subject in their primary environment/setting
- Include key background elements (architecture, furniture, props, scenery)
- Display the spatial relationship between subject and environment
- Maintain environmental consistency across all views
- Background should be detailed and realistic, not plain white
- The environment is as important as the subject itself

Example: If the subject is a conductor, show them in a concert hall with podium, music stands, and stage elements visible in the background.
"""
        
        # 情绪板风格融合 - 强调真实感和摄影质量
        color_palette = ", ".join(mood_board.color_palette) if mood_board.color_palette else "natural, realistic colors"
        
        # 增强视觉风格指南的真实感
        enhanced_visual_guide = f"**Photorealistic style, highly detailed texture, realistic anatomy/structure**, {mood_board.visual_style_guide}"
        
        # 增强光照风格的摄影感
        enhanced_lighting = f"{mood_board.lighting_style}, studio photography feel"
        
        # 增强纹理风格的真实感
        enhanced_texture = f"**Realistic texture, every detail visible, soft and natural tactile feel**, {mood_board.texture_style}"
        
        # 增强风格关键词
        style_keywords_list = mood_board.style_keywords if mood_board.style_keywords else []
        enhanced_keywords = style_keywords_list + ["**photorealistic**", "**hyper-realistic**", "**8k**", "**detailed photography**"]
        style_keywords = ", ".join(enhanced_keywords)
        
        mood_board_requirements = f"""
[Mood Board Integration - MANDATORY]:
- Color Palette: {color_palette} (natural, realistic colors)
- Visual Style Guide: {enhanced_visual_guide}
- Lighting Style: {enhanced_lighting}
- Texture Style: {enhanced_texture}
- Style Keywords: {style_keywords}

[Style Requirements - MUST FOLLOW]:
- Apply EXACT color palette: {color_palette} natural patterns
- Follow lighting approach: {enhanced_lighting}, emphasizing realistic volume
- Use texture treatment: **Realistic quality, macro photography details**
- Maintain visual consistency: **Photorealistic style, looks like a photograph of a real subject**
- Reflect emotional tone: {style_keywords}, **lifelike**
"""
        
        # 根据智能分析结果选择布局 - 强调摄影级别
        layout_mapping = {
            'character_turnaround': f"""
[Layout]: Character reference sheet with three views in one image, presented as a professional photographic chart.
[View Arrangement]: Front view (center), side view (left), back view (right) of the same character
[Consistency]: Same individual in all views, consistent proportions, realistic biology/anatomy throughout
""",
            'creature_study': f"""
[Layout]: Creature study sheet with multiple angles in one image, presented as wildlife photography documentation.
[View Arrangement]: Main view (center), side profile (left), detail study (right)
[Consistency]: Same individual creature from different angles, consistent anatomy and realistic biology
""",
            'object_technical': f"""
[Layout]: Technical object sheet with engineering views in one image, presented as product photography.
[View Arrangement]: Front view (center), side view (left), top view (right), detail view (bottom)
[Consistency]: Same object from different angles, consistent design and realistic materials
""",
            'location_overview': f"""
[Layout]: Location overview sheet with multiple perspectives in one image, presented as architectural photography.
[View Arrangement]: Main view (center), aerial view (top-left), detail view (bottom-right)
[Consistency]: Same location from different angles, consistent realistic atmosphere
""",
            'vehicle_blueprint': f"""
[Layout]: Vehicle blueprint sheet with technical views in one image, presented as automotive photography.
[View Arrangement]: Side profile (center), front view (left), top view (right)
[Consistency]: Same vehicle from different angles, consistent realistic design language
""",
            'abstract_concept': f"""
[Layout]: Concept visualization sheet with multiple representations in one image, presented as fine art photography.
[View Arrangement]: Main representation (center), alternative forms (sides)
[Consistency]: Same concept expressed consistently with photorealistic aesthetics
"""
        }
        
        layout_prompt = layout_mapping.get(subject_analysis.reference_layout, layout_mapping['character_turnaround'])
        
        # 一致性要求 - 强调真实感
        consistency_requirements = ""
        if subject_analysis.consistency_requirements:
            consistency_requirements = f"\n[Consistency Requirements]: {', '.join(subject_analysis.consistency_requirements)} + STRICT photorealistic style adherence"
        else:
            consistency_requirements = "\n[Consistency Requirements]: STRICT photorealistic style adherence across all views"
        
        # 技术要求 - 强调摄影级别质量
        prompt = f"""
{base_prompt}

{mood_board_requirements}

{layout_prompt}

{consistency_requirements}

[Technical Requirements]:
- High resolution **photograph** quality reference sheet (confidence: {subject_analysis.confidence:.2f})
- Clean, professional reference sheet style WITH detailed background environment
- Consistent studio lighting across all views
- Clear details and distinctive features with **photographic aesthetics**
- **Detailed background showing main environment/setting** (NOT plain white)
- **National Geographic / BBC Earth level photography quality**
- Subject and environment both clearly visible and detailed

MANDATORY Style Integration:
- Color Harmony: Use ONLY natural colors: {color_palette}
- Lighting Direction: Follow mood board lighting: {enhanced_lighting}
- Surface Treatment: Apply mood board textures: **Real material/surface quality**
- Visual Language: Maintain mood board guide: **Photography**
- Emotional Resonance: Reflect mood keywords: {style_keywords}, **lifelike**

Professional photographic reference sheet showing multiple views with STRICT realistic style consistency and features.

Technical Parameters:
- style_tags: photorealistic reference sheet, hyper-realistic, 8k, highly detailed texture, professional photography, studio lighting, {style_keywords}
- negative: **anime, cartoon, animated, illustration, drawing, painting, 2d, sketching, stylized, semi-realistic, cel-shading, thick lines, artistic interpretation, non-photographic**
"""
        
        return prompt.strip()
    
    def _get_realistic_type_description(self, subject_type: str) -> str:
        """
        根据主体类型返回真实感描述
        
        Args:
            subject_type: 主体类型
            
        Returns:
            真实感类型描述
        """
        type_mapping = {
            'character': 'realistic human character',
            'animal': 'realistic animal character',
            'creature': 'realistic creature/being',
            'object': 'realistic physical object',
            'location': 'realistic location/environment',
            'vehicle': 'realistic vehicle/machine',
            'abstract': 'realistic abstract concept visualization'
        }
        return type_mapping.get(subject_type, f'realistic {subject_type}')
    
    def _enhance_realistic_description(self, description: str, subject_type: str) -> str:
        """
        增强描述的真实感
        
        Args:
            description: 原始描述
            subject_type: 主体类型
            
        Returns:
            增强后的真实感描述
        """
        # 根据类型添加真实感关键词
        realistic_keywords = {
            'character': 'biologically accurate, realistic anatomy',
            'animal': 'biologically accurate, natural behavior',
            'creature': 'anatomically plausible, realistic features',
            'object': 'physically accurate, realistic materials',
            'location': 'architecturally accurate, realistic environment',
            'vehicle': 'mechanically accurate, realistic engineering',
            'abstract': 'physically plausible, realistic representation'
        }
        
        enhancement = realistic_keywords.get(subject_type, 'realistic and accurate')
        return f"{description}, {enhancement}."