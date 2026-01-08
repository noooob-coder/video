"""
Example usage of structured prompts for AI video generation
Demonstrates the professional prompt templates in action
"""
import sys
from pathlib import Path

# Add src directory to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from src.core.prompt_builder import (
    StructuredPromptBuilder, 
    ImageGenerationParams, 
    VideoGenerationParams
)


def example_keyframe_prompt():
    """Example of structured keyframe generation prompt"""
    print("=== KEYFRAME GENERATION PROMPT EXAMPLE ===")
    
    # Define parameters for cinematic style
    params = ImageGenerationParams(
        aspect_ratio="16:9",
        camera_type="cinematic",
        focal_length="35mm",
        depth_of_field="shallow DOF",
        composition="rule of thirds",
        lighting_key="golden hour",
        lighting_style="rim lighting",
        color_primary="warm tones",
        color_contrast="filmic contrast",
        mood_keywords=["cinematic", "dramatic", "atmospheric"],
        style_tags=["photorealistic", "high detail", "professional lighting", "final render"]
    )
    
    prompt = StructuredPromptBuilder.build_keyframe_prompt(
        scene_description="A young woman in business attire walking briskly on a city street at dawn",
        composition_description="Medium shot with the subject positioned on the right third, urban architecture in background, leading lines from sidewalk perspective",
        mood_board_style="Urban professional aesthetic with warm morning light and clean architectural lines",
        character_description="Professional young woman, confident posture, modern business attire",
        params=params
    )
    
    print(prompt)
    print("\n" + "="*80 + "\n")


def example_character_view_prompt():
    """Example of character reference sheet prompt"""
    print("=== CHARACTER VIEW GENERATION PROMPT EXAMPLE ===")
    
    prompt = StructuredPromptBuilder.build_character_view_prompt(
        character_description="Young professional woman, 25-30 years old, confident demeanor, modern business attire, shoulder-length brown hair, friendly but determined expression",
        view_type="Front view"
    )
    
    print(prompt)
    print("\n" + "="*80 + "\n")


def example_storyboard_prompt():
    """Example of storyboard sketch prompt"""
    print("=== STORYBOARD GENERATION PROMPT EXAMPLE ===")
    
    prompt = StructuredPromptBuilder.build_storyboard_prompt(
        composition_description="Medium shot with subject positioned using rule of thirds, urban background with leading lines from architecture",
        camera_angle="Eye-level angle",
        shot_type="Medium shot",
        mood_board_style="Urban professional aesthetic with clean lines and warm lighting"
    )
    
    print(prompt)
    print("\n" + "="*80 + "\n")


def example_mood_board_prompt():
    """Example of mood board generation prompt"""
    print("=== MOOD BOARD GENERATION PROMPT EXAMPLE ===")
    
    prompt = StructuredPromptBuilder.build_mood_board_prompt(
        style_reference_type="Color palette reference with warm professional tones",
        visual_mood="Confident, professional, urban morning atmosphere",
        color_harmony="Warm golden hour tones balanced with cool architectural blues"
    )
    
    print(prompt)
    print("\n" + "="*80 + "\n")


def example_video_transition_prompt():
    """Example of video transition prompt"""
    print("=== VIDEO TRANSITION GENERATION PROMPT EXAMPLE ===")
    
    params = VideoGenerationParams(
        duration_s=5,
        movement_sequence=["static hold", "smooth dolly forward", "slight tilt up", "final hold"],
        motion_curve="ease-in-out with mid-acceleration",
        stabilization="cinematic-smooth",
        parallax_strength=0.7
    )
    
    prompt = StructuredPromptBuilder.build_video_transition_prompt(
        from_keyframe_desc="Wide shot of city street with woman entering frame from left",
        to_keyframe_desc="Medium shot of woman walking confidently toward camera",
        camera_movement="Smooth dolly forward with slight upward tilt to emphasize confidence",
        params=params
    )
    
    print(prompt)
    print("\n" + "="*80 + "\n")


if __name__ == "__main__":
    print("STRUCTURED PROMPT EXAMPLES FOR AI VIDEO GENERATION")
    print("Based on professional templates for optimal AI model performance")
    print("="*80 + "\n")
    
    example_keyframe_prompt()
    example_character_view_prompt()
    example_storyboard_prompt()
    example_mood_board_prompt()
    example_video_transition_prompt()
    
    print("All prompts are structured using professional templates:")
    print("- Visual Script (Natural Language Description) for image generation")
    print("- Technical Parameters for consistent quality")
    print("- Motion Control for video generation")
    print("- Structured parameters for optimal AI model performance")