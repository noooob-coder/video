"""
Structured Prompt Builder for Image and Video Generation
Based on the professional templates for optimal AI model performance
"""
from typing import Dict, List, Optional, Any
from dataclasses import dataclass


@dataclass
class ImageGenerationParams:
    """Parameters for structured image generation prompts"""
    aspect_ratio: str = "16:9"
    camera_type: str = "static"
    focal_length: str = "50mm"
    depth_of_field: str = "deep DOF"
    composition: str = "rule of thirds"
    lighting_key: str = "natural"
    lighting_style: str = "soft"
    color_primary: str = "natural"
    color_contrast: str = "filmic contrast"
    texture_style: str = "photorealistic"
    mood_keywords: List[str] = None
    style_tags: List[str] = None
    negative_prompts: List[str] = None

    def __post_init__(self):
        if self.mood_keywords is None:
            self.mood_keywords = ["cinematic", "atmospheric"]
        if self.style_tags is None:
            self.style_tags = ["photorealistic", "high detail", "professional lighting"]
        if self.negative_prompts is None:
            self.negative_prompts = ["blurry", "low quality", "distorted", "oversaturated"]


@dataclass
class VideoGenerationParams:
    """Parameters for structured video generation prompts"""
    duration_s: int = 5
    movement_sequence: List[str] = None
    motion_curve: str = "ease-in-out"
    stabilization: str = "cinematic-smooth"
    parallax_strength: float = 0.5
    physics_simulation: List[str] = None
    consistency_guard: List[str] = None
    negative_prompts: List[str] = None

    def __post_init__(self):
        if self.movement_sequence is None:
            self.movement_sequence = ["static hold", "smooth transition", "final hold"]
        if self.physics_simulation is None:
            self.physics_simulation = ["natural motion", "fluid dynamics"]
        if self.consistency_guard is None:
            self.consistency_guard = ["photorealistic", "consistent style", "smooth motion"]
        if self.negative_prompts is None:
            self.negative_prompts = ["morphing", "disappearing objects", "unnatural motion"]


class StructuredPromptBuilder:
    """Builder for creating structured prompts based on professional templates"""

    @staticmethod
    def build_keyframe_prompt(
        scene_description: str,
        composition_description: str,
        mood_board_style: str,
        character_description: Optional[str] = None,
        params: Optional[ImageGenerationParams] = None
    ) -> str:
        """
        Build structured keyframe generation prompt
        Based on Visual Script (Natural Language Description) template
        """
        if params is None:
            params = ImageGenerationParams()

        # Core Dynamic Moment
        core_moment = f"[Core Dynamic Moment]: {scene_description}"
        
        # Environment Construction
        environment = f"[Environment Construction]: {composition_description}"
        
        # Camera specifications
        camera_spec = (f"Camera: {params.camera_type}, {params.focal_length}, "
                      f"{params.depth_of_field}; {params.composition}")
        
        # Lighting
        lighting = (f"Lighting: {params.lighting_key} light source + "
                   f"{params.lighting_style} lighting + atmospheric effects")
        
        # Color
        color = (f"Color: {params.color_primary} color tone, "
                f"{params.color_contrast}, smooth highlight rolloff")
        
        # Texture
        texture = f"Texture: {params.texture_style} materials, detailed surfaces"
        
        # Mood and style
        mood_str = ", ".join(params.mood_keywords)
        style_str = ", ".join(params.style_tags)
        mood = f"Mood: {mood_str}, Rendering style: {style_str}"
        
        # Character consistency (if applicable)
        character_ref = ""
        if character_description:
            character_ref = f"Character Reference: {character_description}, maintain character consistency"
        
        # Mood board style integration
        style_integration = f"Style Integration: {mood_board_style}"
        
        # Combine all elements
        prompt_parts = [
            core_moment,
            environment,
            camera_spec,
            lighting,
            color,
            texture,
            mood,
            style_integration
        ]
        
        if character_ref:
            prompt_parts.append(character_ref)
        
        # Technical parameters
        technical = f"Technical Parameters: aspect_ratio: {params.aspect_ratio}"
        prompt_parts.append(technical)
        
        # Negative prompts
        negative = f"Negative: {', '.join(params.negative_prompts)}"
        prompt_parts.append(negative)
        
        return "\n".join(prompt_parts)

    @staticmethod
    def build_character_view_prompt(
        character_description: str,
        view_type: str = "three_views",
        params: Optional[ImageGenerationParams] = None
    ) -> str:
        """
        Build character reference sheet generation prompt
        Updated to support three views in one image by default
        """
        if params is None:
            params = ImageGenerationParams(
                aspect_ratio="16:9",  # Wide format for three views
                composition="center frame",
                style_tags=["character sheet", "turnaround", "reference design", "clean background"]
            )

        if view_type == "three_views":
            prompt = f"""
[Character Description]: {character_description}
[Layout]: Character turnaround sheet with three views in one image
[View Arrangement]: Front view (center), side view (left), back view (right) of the same character
[Style Consistency]: Clean background, consistent lighting, character design sheet style
[Technical Specs]: High resolution, clear details, reference quality

Character turnaround reference sheet showing the same character in three poses:
- Front view: character facing forward, full body view
- Side view: character in profile, same proportions
- Back view: character facing away, back details visible

Camera: Static, even lighting across all views
Background: Pure white or neutral gray, clean and minimal
Style: Professional character design reference, animation/game concept art style
Quality: High-quality reference sheet, consistent character design

Technical Parameters:
- aspect_ratio: {params.aspect_ratio}
- style_tags: {', '.join(params.style_tags)}
- negative: multiple different characters, inconsistent design, cluttered background, blurry details
"""
        else:
            # Fallback for single view (legacy support)
            prompt = f"""
[Character Description]: {character_description}
[View Type]: {view_type} character reference sheet
[Style Consistency]: Clean background, consistent lighting, character design sheet style
[Technical Specs]: High resolution, clear details, reference quality

Camera: Static, centered composition, even lighting
Background: Pure white or neutral gray, no distractions
Style: Character design reference, consistent proportions, clear details
Quality: Professional character sheet, animation reference quality

Technical Parameters:
- aspect_ratio: {params.aspect_ratio}
- style_tags: {', '.join(params.style_tags)}
- negative: background elements, inconsistent lighting, blurry details, multiple poses
"""
        return prompt.strip()

    @staticmethod
    def build_storyboard_prompt(
        composition_description: str,
        camera_angle: str,
        shot_type: str,
        mood_board_style: str,
        params: Optional[ImageGenerationParams] = None
    ) -> str:
        """
        Build storyboard sketch generation prompt
        """
        if params is None:
            params = ImageGenerationParams(
                style_tags=["storyboard", "sketch", "line art", "composition reference"]
            )

        prompt = f"""
[Composition Reference]: {composition_description}
[Sketch Style]: Simple line art, composition focus, layout reference
[Camera Specs]: {camera_angle}, {shot_type}
[Style Integration]: {mood_board_style}

Style: Storyboard sketch, line art, composition reference, black and white or simple colors
Focus: Layout and composition over details, clear visual hierarchy
Technical: Clean lines, readable composition, reference quality

Technical Parameters:
- aspect_ratio: {params.aspect_ratio}
- style_tags: {', '.join(params.style_tags)}
- negative: photorealistic, detailed rendering, complex colors, finished artwork
"""
        return prompt.strip()

    @staticmethod
    def build_mood_board_prompt(
        style_reference_type: str,
        visual_mood: str,
        color_harmony: str,
        params: Optional[ImageGenerationParams] = None
    ) -> str:
        """
        Build mood board visual generation prompt
        """
        if params is None:
            params = ImageGenerationParams(
                style_tags=["mood board", "style reference", "atmospheric", "professional"]
            )

        prompt = f"""
[Style Reference Type]: {style_reference_type}
[Visual Mood]: {visual_mood}
[Color Harmony]: {color_harmony}

Style: Mood board reference, style guide, visual inspiration, atmospheric
Quality: Professional reference quality, clear style direction, inspirational
Composition: Style-focused, mood-driven, reference quality

Technical Parameters:
- aspect_ratio: {params.aspect_ratio}
- style_tags: {', '.join(params.style_tags)}
- negative: specific subjects, narrative elements, character focus
"""
        return prompt.strip()

    @staticmethod
    def build_video_transition_prompt(
        from_keyframe_desc: str,
        to_keyframe_desc: str,
        camera_movement: str,
        params: Optional[VideoGenerationParams] = None
    ) -> str:
        """
        Build video transition generation prompt
        Based on Motion Control template
        """
        if params is None:
            params = VideoGenerationParams()

        movement_sequence = " → ".join(params.movement_sequence)
        
        prompt = f"""
Motion Control:
duration_s: {params.duration_s}
movement: {movement_sequence}
motion_curve: {params.motion_curve}
stabilization: {params.stabilization}
parallax: enabled, strength: {params.parallax_strength}

Visual Consistency Control:
focus_target: maintain focus on main subject
grain: match source images
grade: consistent color grading

Shot Notes:
0–1s: {from_keyframe_desc} + camera movement initiation
1–{params.duration_s-1}s: {camera_movement} transition
{params.duration_s-1}–{params.duration_s}s: {to_keyframe_desc} + final composition hold

Technical Parameters:
- aspect_ratio: 16:9
- physics_simulation: {', '.join(params.physics_simulation)}
- consistency_guard: {', '.join(params.consistency_guard)}
- negative: {', '.join(params.negative_prompts)}
"""
        return prompt.strip()