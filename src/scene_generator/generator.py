"""
场景生成器 (v6.3)
场景优先架构：使用 Stage 1a 预定义的场景，直接生成参考图
不再需要事后分析 environment 字段
"""
from typing import Optional, List, Dict
import yaml
from pathlib import Path
from datetime import datetime

from ..models import Script, SceneReference, MultiSceneReference, SceneDefinition
from ..core import PromptManager, ImageGenerator
from ..interfaces import IGenerator


class SceneGenerator(IGenerator):
    """场景生成器 - v6.3 场景优先架构"""

    def __init__(self, config_path: Optional[str] = None):
        """
        初始化场景生成器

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
        self.scene_dir = Path(self.output_config.get('scene_dir', 'outputs/scenes'))
        self.scene_dir.mkdir(parents=True, exist_ok=True)

        self._prompt_manager = PromptManager()

        # 初始化图像生成API客户端
        self._image_generator = ImageGenerator(self._config_path)

        print("  [OK] SceneGenerator initialized (scene-first mode v6.3)")

    def generate(
        self,
        script: Script,
        visual_style: Optional[str] = None,
        session_id: Optional[str] = None
    ) -> MultiSceneReference:
        """
        基于剧本生成多个场景参考图

        v6.3: 优先使用预定义的场景（scene_definitions），
              如果没有则回退到 environment 分析

        Args:
            script: 审核通过的剧本（包含 scene_definitions 和 shots）
            visual_style: 视觉风格（可选）
            session_id: 会话ID（可选，用于文件命名一致性）

        Returns:
            MultiSceneReference对象（包含多个场景和镜头映射）
        """
        self._session_id = session_id or datetime.now().strftime("%Y%m%d_%H%M%S")

        print(f"  [SceneGenerator] Generating scenes (session: {self._session_id})...")

        # v6.3: 检查是否有预定义场景
        if script.scene_definitions:
            print(f"    Using pre-defined scenes from Stage 1a ({len(script.scene_definitions)} scenes)")
            return self._generate_from_definitions(script, visual_style)
        else:
            print(f"    No pre-defined scenes, falling back to environment analysis")
            return self._generate_from_analysis(script, visual_style)

    def _generate_from_definitions(
        self,
        script: Script,
        visual_style: Optional[str] = None
    ) -> MultiSceneReference:
        """
        v6.3: 基于预定义场景生成参考图

        Args:
            script: 剧本对象（包含 scene_definitions）
            visual_style: 视觉风格

        Returns:
            MultiSceneReference
        """
        scene_references = []
        shot_scene_mapping = {}

        # 为每个预定义场景生成参考图
        for i, scene_def in enumerate(script.scene_definitions):
            print(f"    Generating scene {i+1}/{len(script.scene_definitions)}: {scene_def.scene_name[:30]}...")

            scene_ref = self._generate_scene_from_definition(
                scene_def=scene_def,
                script=script,
                visual_style=visual_style,
                scene_index=i
            )
            scene_references.append(scene_ref)

        # 建立镜头到场景的映射（基于 shot.scene_id）
        for i, shot in enumerate(script.shots):
            if shot.scene_id:
                shot_scene_mapping[i] = shot.scene_id
            else:
                # 如果镜头没有 scene_id，使用第一个场景
                shot_scene_mapping[i] = script.scene_definitions[0].scene_id if script.scene_definitions else "scene_default"

        print(f"    Shot-Scene mapping: {shot_scene_mapping}")

        return MultiSceneReference(
            scenes=scene_references,
            shot_scene_mapping=shot_scene_mapping
        )

    def _generate_scene_from_definition(
        self,
        scene_def: SceneDefinition,
        script: Script,
        visual_style: Optional[str],
        scene_index: int
    ) -> SceneReference:
        """
        基于场景定义生成单个场景参考图

        Args:
            scene_def: 场景定义
            script: 剧本对象
            visual_style: 视觉风格
            scene_index: 场景索引

        Returns:
            SceneReference
        """
        # 构建场景图片生成提示词
        prompt = self._build_scene_prompt_from_definition(scene_def, script, visual_style)

        # 生成场景图片
        safe_scene_name = "".join(c if c.isalnum() else "_" for c in scene_def.scene_name[:20])
        image_filename = f"{self._session_id}_scene_{scene_index:02d}_{safe_scene_name}.png"
        image_path = self.scene_dir / image_filename

        scene_image_path = None
        try:
            print(f"      Generating scene image: {scene_def.scene_name[:30]}...")
            self._image_generator.generate(prompt, str(image_path))

            if image_path.exists() and image_path.stat().st_size > 0:
                print(f"      [OK] Scene image generated")
                scene_image_path = str(image_path)
            else:
                print(f"      [FAILED] Scene image file is empty or missing")
        except Exception as e:
            print(f"      [FAILED] Scene image generation failed: {e}")

        # 提取风格元素
        color_palette, style_keywords = self._extract_style_from_definition(scene_def)

        return SceneReference(
            scene_image_path=scene_image_path,
            image_path=scene_image_path,
            scene_id=scene_def.scene_id,
            scene_name=scene_def.scene_name,
            environment_description=scene_def.description,
            color_palette=color_palette,
            style_keywords=style_keywords,
            visual_style_guide=f"Style: {visual_style or 'Photorealistic'} | Scene: {scene_def.scene_name}",
            lighting_style=scene_def.lighting or self._determine_lighting_style([scene_def.location_type]),
            lighting_direction=self._determine_lighting_direction([scene_def.location_type]),
            atmosphere=scene_def.atmosphere or "Professional cinematic atmosphere",
            # v7.3: 传递背景人物设定
            background_people=getattr(scene_def, 'background_people', 'NONE') or 'NONE',
            # v7.3: 传递关键元素
            key_elements=scene_def.key_elements or []
        )

    def _build_scene_prompt_from_definition(
        self,
        scene_def: SceneDefinition,
        script: Script,
        visual_style: Optional[str]
    ) -> str:
        """基于场景定义构建提示词 (v7.5 使用智能背景元素)"""
        from src.models import ElementImportance

        key_elements = "\n".join([f"   - {elem}" for elem in scene_def.key_elements]) if scene_def.key_elements else "   - Props appropriate for the scene"

        # v7.5: 使用智能背景元素系统
        elements_section = ""
        if scene_def.has_background_elements():
            # 按重要性分组
            critical_elements = [e for e in scene_def.background_elements if e.importance == ElementImportance.CRITICAL]
            high_elements = [e for e in scene_def.background_elements if e.importance == ElementImportance.HIGH]
            medium_elements = [e for e in scene_def.background_elements if e.importance == ElementImportance.MEDIUM]

            if critical_elements:
                elements_section += """
═══════════════════════════════════════════════════════════════
⚠️⚠️⚠️ CRITICAL ELEMENTS (MUST BE VISIBLE) ⚠️⚠️⚠️
═══════════════════════════════════════════════════════════════

These elements define the scene's identity and MUST be clearly visible:

"""
                for elem in critical_elements:
                    elements_section += f"""
{elem.category.upper()}: {elem.description}
→ WHY CRITICAL: {elem.reasoning}
→ CONSISTENCY: {elem.consistency.value}
→ This element MUST be prominent and clear in the generated image
"""

            if high_elements:
                elements_section += """
═══════════════════════════════════════════════════════════════
⚠️ HIGH IMPORTANCE ELEMENTS
═══════════════════════════════════════════════════════════════

"""
                for elem in high_elements:
                    elements_section += f"{elem.category}: {elem.description}\n"

            if medium_elements:
                elements_section += """
MEDIUM IMPORTANCE ELEMENTS (Add atmosphere):

"""
                for elem in medium_elements:
                    elements_section += f"{elem.category}: {elem.description}\n"

            elements_section += """
⚠️ CONSISTENCY RULES:
1. These elements will appear in ALL shots of this scene
2. Maintain consistent appearance, position, and state
3. Prioritize CRITICAL elements - they must be prominent
4. NO main characters or protagonists in the frame
5. Keep foreground clear for subject insertion later
"""
        else:
            # 向后兼容：如果没有智能元素，使用旧的 background_people 字段
            background_people = getattr(scene_def, 'background_people', 'NONE') or 'NONE'
            has_background_people = background_people.upper() != 'NONE' and background_people.strip() != ''

            if has_background_people:
                elements_section = f"""
═══════════════════════════════════════════════════════════════
⚠️ BACKGROUND PEOPLE REQUIREMENTS
═══════════════════════════════════════════════════════════════

BACKGROUND: {background_people}

1. INCLUDE BACKGROUND PEOPLE AS DESCRIBED
2. NO main characters in the frame
3. Keep foreground clear for subject insertion
"""
            else:
                elements_section = """
═══════════════════════════════════════════════════════════════
⚠️⚠️⚠️ NO BACKGROUND PEOPLE IN THIS SCENE ⚠️⚠️⚠️
═══════════════════════════════════════════════════════════════

ABSOLUTELY NO PEOPLE in this scene.
Show ONLY the location/setting/environment.
"""

        return f"""Generate a SCENE REFERENCE IMAGE for visual consistency.

STORY THEME: {script.theme}

SCENE: {scene_def.scene_name}
SCENE IDENTITY: {scene_def.scene_identity or 'General scene'}
LOCATION TYPE: {scene_def.location_type}
DESCRIPTION: {scene_def.description}
ATMOSPHERE: {scene_def.atmosphere or 'Professional cinematic'}
LIGHTING: {scene_def.lighting or 'Cinematic lighting'}

KEY ELEMENTS TO INCLUDE:
{key_elements}

{elements_section}

═══════════════════════════════════════════════════════════════
⚠️⚠️⚠️ MANDATORY STYLE: ULTRA-REALISTIC PHOTOGRAPHY ONLY ⚠️⚠️⚠️
═══════════════════════════════════════════════════════════════

CRITICAL: Generate ONLY photorealistic, cinema-quality imagery.
This MUST look like a professional film production still or location photography.

✓ REQUIRED:
- Real-world photography aesthetic (like location scouting photos or film production stills)
- Natural textures (wood grain, fabric weave, metal surfaces, concrete texture)
- Photographic lighting (natural light, practical lights, or cinematic lighting)
- Realistic materials and surfaces
- Cinema-quality rendering (like Hollywood film sets)
- Professional photography aesthetic

❌ ABSOLUTELY FORBIDDEN:
- Anime, manga, Japanese animation style
- Cartoon, illustrated, drawn appearance
- 2D animation, cel-shaded, flat rendering
- Stylized, artistic, non-photographic rendering
- Painted or digital art look
- Concept art or illustration style
- Semi-realistic or stylized rendering

This MUST look like a photograph of a REAL LOCATION taken with a professional camera.
Think: film production still, location photography, architectural photography.
{elements_section}
═══════════════════════════════════════════════════════════════
COMPOSITION & QUALITY
═══════════════════════════════════════════════════════════════

1. LEAVE SPACE FOR SUBJECT:
   ✓ Keep main area clear for subject to be added later
   ✓ Consider natural standing/sitting positions
   ✓ Ensure lighting direction supports later compositing

2. VISUAL QUALITY:
   ✓ PHOTOREALISTIC, cinema-quality
   ✓ Professional cinematography aesthetic
   ✓ High resolution, sharp details
   ✓ 16:9 aspect ratio composition

═══════════════════════════════════════════════════════════════
⚠️⚠️⚠️ CRITICAL: REFERENCE IMAGE FOR CONSISTENCY ⚠️⚠️⚠️
═══════════════════════════════════════════════════════════════

This image will be used as the MASTER REFERENCE for ALL shots in this scene.
EVERY element you include here MUST appear consistently in all subsequent frames:
- Same architectural layout
- Same lighting setup and direction
- Same props and furniture positions
- Same background people (if any) density and arrangement
- Same color palette and atmosphere

OUTPUT: One professional PHOTOREALISTIC cinematic scene reference image."""

    def _extract_style_from_definition(self, scene_def: SceneDefinition) -> tuple:
        """从场景定义提取风格元素"""
        location_type = scene_def.location_type.lower()

        # 根据场所类型设置默认风格
        if any(word in location_type for word in ["concert", "theater", "stage", "backstage"]):
            color_palette = ["#1A1A2E", "#16213E", "#E94560"]
            style_keywords = ["elegant", "dramatic", "theatrical"]
        elif any(word in location_type for word in ["nature", "outdoor", "forest", "park"]):
            color_palette = ["#2D5016", "#4A7023", "#8BC34A"]
            style_keywords = ["natural", "organic", "serene"]
        elif any(word in location_type for word in ["city", "urban", "street"]):
            color_palette = ["#263238", "#455A64", "#FF6F00"]
            style_keywords = ["urban", "modern", "dynamic"]
        else:
            color_palette = ["#2C3E50", "#34495E", "#7F8C8D"]
            style_keywords = ["cinematic", "atmospheric", "professional"]

        return color_palette, style_keywords

    def _generate_from_analysis(
        self,
        script: Script,
        visual_style: Optional[str] = None
    ) -> MultiSceneReference:
        """
        回退方案：基于 environment 字段分析生成场景（v6.2 逻辑）

        Args:
            script: 剧本对象
            visual_style: 视觉风格

        Returns:
            MultiSceneReference
        """
        # Step 1: 分析剧本，提取不同场景
        unique_scenes = self._analyze_unique_scenes(script)
        print(f"    Found {len(unique_scenes)} unique scenes (from analysis)")

        # Step 2: 建立镜头到场景的映射
        shot_scene_mapping = self._build_shot_scene_mapping(script, unique_scenes)

        # Step 3: 为每个独特场景生成参考图
        scene_references = []
        for i, scene_info in enumerate(unique_scenes):
            print(f"    Generating scene {i+1}/{len(unique_scenes)}: {scene_info['name'][:30]}...")
            scene_ref = self._generate_single_scene(
                scene_info=scene_info,
                script=script,
                visual_style=visual_style,
                scene_index=i
            )
            scene_references.append(scene_ref)

        return MultiSceneReference(
            scenes=scene_references,
            shot_scene_mapping=shot_scene_mapping
        )

    def _analyze_unique_scenes(self, script: Script) -> List[Dict]:
        """
        分析剧本，提取独特的场景

        Args:
            script: 剧本对象

        Returns:
            List[Dict]: 独特场景列表，每个包含 {id, name, description, shot_indices}
        """
        unique_scenes = []
        scene_map = {}  # 用于去重

        if not hasattr(script, 'shots') or not script.shots:
            # 没有结构化数据，创建单一默认场景
            return [{
                'id': 'scene_0',
                'name': f"Scene for {script.theme}",
                'description': script.theme,
                'shot_indices': list(range(len(script.shots) if script.shots else 0)),
                'environments': [script.theme]
            }]

        for i, shot in enumerate(script.shots):
            env = getattr(shot, 'environment', '') or ''

            # 提取场景关键特征用于去重
            scene_key = self._extract_scene_key(env)

            if scene_key not in scene_map:
                scene_id = f"scene_{len(scene_map)}"
                scene_map[scene_key] = {
                    'id': scene_id,
                    'name': scene_key,
                    'description': env,
                    'shot_indices': [i],
                    'environments': [env]
                }
            else:
                scene_map[scene_key]['shot_indices'].append(i)
                if env not in scene_map[scene_key]['environments']:
                    scene_map[scene_key]['environments'].append(env)

        unique_scenes = list(scene_map.values())

        # 如果没有提取到场景，创建默认场景
        if not unique_scenes:
            unique_scenes = [{
                'id': 'scene_0',
                'name': f"Scene for {script.theme}",
                'description': script.theme,
                'shot_indices': list(range(len(script.shots) if script.shots else 0)),
                'environments': [script.theme]
            }]

        return unique_scenes

    def _extract_scene_key(self, environment: str) -> str:
        """
        从环境描述中提取场景关键特征（用于去重）
        使用优先级权重和词边界匹配，更具体的场景类型优先匹配

        Args:
            environment: 环境描述

        Returns:
            str: 场景关键特征
        """
        import re
        env_lower = environment.lower()

        # 场景类型关键词（按优先级排序，更具体的在前）
        # 优先级: 具体场所 > 通用场所 > 环境类型
        location_keywords_priority = [
            # 高优先级：具体场所（表演/艺术相关）
            ('backstage', ['backstage', 'dressing room', 'green room', 'behind the stage', 'behind stage']),
            ('concert hall', ['concert hall', 'concert venue', 'music hall', 'auditorium', 'symphony hall', 'philharmonic']),
            ('theater', ['theater', 'theatre', 'opera house', 'playhouse', 'performance hall', 'drama hall']),
            ('recording studio', ['recording studio', 'sound studio', 'music studio']),

            # 高优先级：具体场所（其他）
            ('restaurant', ['restaurant', 'cafe', 'diner', 'bistro']),
            ('classroom', ['classroom', 'lecture hall', 'school room']),
            ('hospital', ['hospital', 'clinic', 'medical center', 'emergency room']),
            ('airport', ['airport', 'terminal', 'departure hall', 'arrival hall']),
            ('train station', ['train station', 'railway station']),
            ('subway', ['subway station', 'metro station', 'underground station']),

            # 中优先级：通用场所
            ('stage', ['on stage', 'the stage', 'main stage', 'center stage', 'performance area']),
            ('office', ['office', 'workplace', 'cubicle', 'workspace']),
            ('hotel', ['hotel', 'motel', 'inn']),
            ('shop', ['shop', 'store', 'boutique', 'mall', 'market']),
            ('gym', ['gym', 'fitness center', 'workout room']),
            ('library', ['library', 'reading room']),
            ('museum', ['museum', 'gallery', 'exhibition hall']),

            # 中低优先级：居住场所（需要更严格的匹配）
            ('kitchen', ['in the kitchen', 'kitchen area', 'cooking area']),
            ('bedroom', ['in the bedroom', 'bedroom', 'sleeping room']),
            ('living room', ['living room', 'lounge', 'sitting room']),
            ('bathroom', ['bathroom', 'restroom', 'washroom']),
            ('dining room', ['dining room', 'dining area']),

            # 低优先级：环境类型
            ('street', ['street', 'road', 'avenue', 'sidewalk', 'alley', 'lane']),
            ('park', ['park', 'garden', 'playground', 'square']),
            ('city', ['city', 'urban', 'downtown', 'skyline', 'cityscape']),
            ('forest', ['forest', 'woods', 'jungle', 'woodland']),
            ('beach', ['beach', 'ocean', 'sea', 'coast', 'shore', 'seaside']),
            ('mountain', ['mountain', 'hill', 'peak', 'cliff', 'highland']),
            ('river', ['river', 'lake', 'pond', 'waterfall', 'stream']),
            ('desert', ['desert', 'sand dunes']),
            ('countryside', ['countryside', 'rural', 'farm', 'field', 'meadow']),
        ]

        # 需要词边界匹配的模糊词（避免 "leaves home" 匹配到 home）
        boundary_required_keywords = {
            'home': [r'\bat home\b', r'\bhome\b(?!\s+to)', r'\btheir home\b', r'\bhis home\b', r'\bher home\b'],
            'house': [r'\bin the house\b', r'\bthe house\b', r'\btheir house\b'],
            'apartment': [r'\bin the apartment\b', r'\bthe apartment\b', r'\btheir apartment\b'],
            'platform': [r'\bon the platform\b', r'\bthe platform\b'],  # 避免与 train platform 混淆
        }

        # 第一遍：按优先级顺序匹配（使用简单包含检查）
        for scene_type, keywords in location_keywords_priority:
            for keyword in keywords:
                if keyword in env_lower:
                    return scene_type

        # 第二遍：检查需要词边界的关键词
        for scene_type, patterns in boundary_required_keywords.items():
            for pattern in patterns:
                if re.search(pattern, env_lower):
                    return scene_type

        # 如果没有匹配，使用环境描述的前30个字符作为key
        return environment[:30].strip() if environment else "default_scene"

    def _build_shot_scene_mapping(
        self,
        script: Script,
        unique_scenes: List[Dict]
    ) -> Dict[int, str]:
        """
        建立镜头到场景的映射

        Args:
            script: 剧本对象
            unique_scenes: 独特场景列表

        Returns:
            Dict[int, str]: {shot_index: scene_id}
        """
        mapping = {}

        for scene_info in unique_scenes:
            for shot_idx in scene_info['shot_indices']:
                mapping[shot_idx] = scene_info['id']

        # 确保所有镜头都有映射
        default_scene_id = unique_scenes[0]['id'] if unique_scenes else 'scene_0'
        total_shots = len(script.shots) if script.shots else 0
        for i in range(total_shots):
            if i not in mapping:
                mapping[i] = default_scene_id

        return mapping

    def _generate_single_scene(
        self,
        scene_info: Dict,
        script: Script,
        visual_style: Optional[str],
        scene_index: int
    ) -> SceneReference:
        """
        生成单个场景参考图

        Args:
            scene_info: 场景信息
            script: 剧本对象
            visual_style: 视觉风格
            scene_index: 场景索引

        Returns:
            SceneReference: 场景参考对象
        """
        # 合并该场景的所有环境描述
        environments = scene_info.get('environments', [])
        env_description = " | ".join(environments[:3])

        # 构建场景描述
        scene_description = f"""Theme: {script.theme}
Scene: {scene_info['name']}
Environments: {env_description}
Visual Style: {visual_style or 'Photorealistic, cinema-quality'}"""

        # 生成场景图片
        scene_image_path = self._generate_scene_image(
            scene_info=scene_info,
            script=script,
            scene_index=scene_index
        )

        # 如果场景图片生成失败，记录警告但继续（使用 None）
        if scene_image_path is None:
            print(f"      [WARNING] Scene {scene_info['name']} has no reference image")

        # 提取风格元素
        color_palette, style_keywords = self._extract_style_elements(script, environments)

        # 生成视觉风格指南
        visual_style_guide = self._build_visual_style_guide(script, environments, visual_style)

        return SceneReference(
            scene_image_path=scene_image_path,
            image_path=scene_image_path,  # 别名
            scene_id=scene_info['id'],
            scene_name=scene_info['name'],
            environment_description=env_description,
            color_palette=color_palette,
            style_keywords=style_keywords,
            visual_style_guide=visual_style_guide,
            lighting_style=self._determine_lighting_style(environments),
            lighting_direction=self._determine_lighting_direction(environments),
            atmosphere=self._determine_atmosphere_from_env(environments)
        )

    def _generate_scene_image(
        self,
        scene_info: Dict,
        script: Script,
        scene_index: int
    ) -> str:
        """
        生成场景图片（纯背景，无人物）

        Args:
            scene_info: 场景信息
            script: 剧本对象
            scene_index: 场景索引

        Returns:
            str: 图片路径
        """
        timestamp = self._session_id
        environments = scene_info.get('environments', [])
        scene_name = scene_info.get('name', 'scene')

        # 提取关键物品
        key_objects = self._extract_key_objects_for_scene(script, scene_info)

        # 构建纯背景场景提示词
        prompt = f"""Generate a PURE BACKGROUND SCENE IMAGE with NO PEOPLE or CHARACTERS.

STORY THEME: {script.theme}

SCENE TYPE: {scene_name}

ENVIRONMENTS TO SHOW:
{chr(10).join([f"   - {env}" for env in environments[:3]])}

KEY OBJECTS/PROPS TO INCLUDE:
{key_objects}

═══════════════════════════════════════════════════════════════
⚠️ MANDATORY STYLE: PHOTOREALISTIC ONLY
═══════════════════════════════════════════════════════════════

This workflow REQUIRES photorealistic style. DO NOT use:
❌ Anime, manga, cartoon, or illustrated styles
❌ Stylized, cel-shaded, or 2D animation aesthetics
❌ Painted or artistic interpretations

REQUIRED: Realistic textures, natural lighting,
photographic quality, cinema-grade rendering.

═══════════════════════════════════════════════════════════════
⚠️⚠️⚠️ CRITICAL REQUIREMENTS - PURE BACKGROUND ONLY ⚠️⚠️⚠️
═══════════════════════════════════════════════════════════════

1. ABSOLUTELY NO PEOPLE OR CHARACTERS:
   ❌ NO humans, people, persons, figures, silhouettes
   ❌ NO body parts (hands, feet, faces, shadows of people)
   ❌ NO characters, actors, performers, subjects
   ❌ NO crowds, audiences, groups of people
   ❌ NO implied human presence (recently used items, warm seats)

2. PURE ENVIRONMENT ONLY:
   ✓ Show ONLY the location/setting/environment
   ✓ Include architectural elements, furniture, props
   ✓ Show natural or artificial lighting on the space
   ✓ Capture the atmosphere and mood of the empty space

3. COMPOSITION FOR SUBJECT INSERTION:
   ✓ Leave clear space in the frame for subject to be composited later
   ✓ Consider where a person would naturally stand/sit
   ✓ Ensure lighting direction is consistent for later compositing
   ✓ Maintain proper perspective for human-scale subjects

4. VISUAL QUALITY:
   ✓ PHOTOREALISTIC, cinema-quality (NOT anime/cartoon)
   ✓ Professional cinematography aesthetic
   ✓ High resolution, sharp details
   ✓ 16:9 aspect ratio composition
   ✓ Natural lighting appropriate for the scene

5. FORBIDDEN ELEMENTS:
   ❌ NO anime, cartoon, or illustrated styles
   ❌ NO mood board layouts or collages
   ❌ NO multiple panels, grids, or split screens
   ❌ NO text, labels, titles, or annotations
   ❌ NO color palette swatches

THINK OF THIS AS: An empty PHOTOREALISTIC movie set, ready for actors to enter.

OUTPUT: One professional PHOTOREALISTIC cinematic background image showing an empty scene."""

        # 使用场景名称生成文件名
        safe_scene_name = "".join(c if c.isalnum() else "_" for c in scene_name[:20])
        image_filename = f"{timestamp}_scene_{scene_index:02d}_{safe_scene_name}.png"
        image_path = self.scene_dir / image_filename

        try:
            print(f"      Generating scene image: {scene_name[:30]}...")
            self._image_generator.generate(prompt, str(image_path))

            # 验证生成的文件是否有效
            if image_path.exists() and image_path.stat().st_size > 0:
                print(f"      [OK] Scene image generated")
                return str(image_path)
            else:
                print(f"      [FAILED] Scene image file is empty or missing")
                return None
        except Exception as e:
            print(f"      [FAILED] Scene image generation failed: {e}")
            return None

    def _extract_key_objects_for_scene(self, script: Script, scene_info: Dict) -> str:
        """
        从剧本中提取该场景相关的关键物品

        Args:
            script: 剧本对象
            scene_info: 场景信息

        Returns:
            str: 关键物品描述
        """
        objects = []
        shot_indices = scene_info.get('shot_indices', [])

        if hasattr(script, 'shots') and script.shots:
            for i in shot_indices:
                if i < len(script.shots):
                    shot = script.shots[i]
                    if hasattr(shot, 'visual_description') and shot.visual_description:
                        desc = shot.visual_description.lower()

                        # 物品关键词库
                        common_objects = [
                            "piano", "keyboard", "violin", "guitar", "drum", "cello",
                            "podium", "baton", "music stand", "sheet music", "score",
                            "microphone", "speaker", "amplifier",
                            "chair", "table", "desk", "sofa", "bed", "shelf", "cabinet",
                            "lamp", "chandelier", "spotlight",
                            "door", "window", "curtain", "screen", "mirror",
                            "stairs", "elevator", "hallway", "corridor", "entrance",
                            "column", "arch", "balcony", "railing",
                            "clock", "phone", "computer", "camera", "umbrella",
                            "glass", "cup", "bottle", "plate"
                        ]

                        for obj in common_objects:
                            if obj in desc and obj not in objects:
                                objects.append(obj)
                                if len(objects) >= 5:
                                    break

                if len(objects) >= 5:
                    break

        if not objects:
            objects = [f"props appropriate for {scene_info.get('name', 'the scene')}"]

        return "\n".join([f"   - {obj}" for obj in objects])

    def _extract_style_elements(self, script: Script, environments: List[str]) -> tuple:
        """
        提取风格元素

        Args:
            script: 剧本对象
            environments: 环境列表

        Returns:
            tuple: (color_palette, style_keywords)
        """
        color_palette = ["#2C3E50", "#34495E", "#7F8C8D"]
        style_keywords = ["cinematic", "atmospheric", "professional"]

        theme_lower = script.theme.lower() if script.theme else ""
        env_text = " ".join(environments).lower()

        if any(word in theme_lower or word in env_text for word in ["concert", "music", "orchestra"]):
            color_palette = ["#1A1A2E", "#16213E", "#E94560"]
            style_keywords = ["elegant", "dramatic", "theatrical"]
        elif any(word in theme_lower or word in env_text for word in ["nature", "outdoor", "forest", "park"]):
            color_palette = ["#2D5016", "#4A7023", "#8BC34A"]
            style_keywords = ["natural", "organic", "serene"]
        elif any(word in theme_lower or word in env_text for word in ["city", "urban", "street"]):
            color_palette = ["#263238", "#455A64", "#FF6F00"]
            style_keywords = ["urban", "modern", "dynamic"]

        return color_palette, style_keywords

    def _determine_lighting_style(self, environments: List[str]) -> str:
        """根据环境确定光照风格"""
        env_text = " ".join(environments).lower()

        if any(word in env_text for word in ["concert", "stage", "theater"]):
            return "Dramatic stage lighting with spotlights and ambient fill"
        elif any(word in env_text for word in ["outdoor", "nature", "park"]):
            return "Natural daylight with soft shadows"
        elif any(word in env_text for word in ["office", "indoor", "room"]):
            return "Soft indoor lighting with practical light sources"
        else:
            return "Cinematic lighting with balanced exposure"

    def _determine_lighting_direction(self, environments: List[str]) -> str:
        """根据环境确定光源方向"""
        env_text = " ".join(environments).lower()

        if any(word in env_text for word in ["concert", "stage", "theater", "performance"]):
            return "top-front (stage spotlights from above)"
        elif any(word in env_text for word in ["outdoor", "nature", "park", "street", "city"]):
            return "top-left (natural sunlight)"
        elif any(word in env_text for word in ["office", "room", "indoor", "home"]):
            return "side-left (window light or practical sources)"
        elif any(word in env_text for word in ["night", "evening", "dark"]):
            return "top-front (artificial lighting)"
        else:
            return "top-left (cinematic key light)"

    def _build_visual_style_guide(
        self,
        script: Script,
        environments: List[str],
        visual_style: Optional[str] = None
    ) -> str:
        """构建视觉风格指南"""
        style = visual_style if visual_style else "Photorealistic, cinema-quality"
        theme_lower = script.theme.lower() if script.theme else ""
        env_text = " ".join(environments).lower()

        guide_parts = [f"Style: {style}"]

        if any(word in theme_lower for word in ["concert", "performance", "music"]):
            guide_parts.append("Aesthetic: Dramatic theatrical lighting, rich shadows, elegant composition")
        elif any(word in theme_lower for word in ["action", "chase", "thriller"]):
            guide_parts.append("Aesthetic: High contrast, dynamic angles, tension-building composition")
        elif any(word in theme_lower for word in ["romance", "love", "wedding"]):
            guide_parts.append("Aesthetic: Soft warm tones, intimate framing, romantic atmosphere")
        elif any(word in theme_lower for word in ["nature", "outdoor", "landscape"]):
            guide_parts.append("Aesthetic: Natural lighting, expansive views, organic textures")
        else:
            guide_parts.append("Aesthetic: Professional cinematic quality, balanced composition")

        if any(word in env_text for word in ["night", "dark", "evening"]):
            guide_parts.append("Mood: Low-key lighting, atmospheric shadows")
        elif any(word in env_text for word in ["day", "bright", "sunny"]):
            guide_parts.append("Mood: High-key lighting, clear visibility")

        return " | ".join(guide_parts)

    def _determine_atmosphere_from_env(self, environments: List[str]) -> str:
        """根据环境确定氛围"""
        env_text = " ".join(environments).lower()

        if any(word in env_text for word in ["concert", "stage", "theater"]):
            return "Anticipation and artistic elegance"
        elif any(word in env_text for word in ["outdoor", "nature", "park"]):
            return "Peaceful and natural serenity"
        elif any(word in env_text for word in ["city", "urban", "street"]):
            return "Dynamic urban energy"
        elif any(word in env_text for word in ["home", "room", "indoor"]):
            return "Intimate and comfortable"
        else:
            return "Professional cinematic atmosphere"
