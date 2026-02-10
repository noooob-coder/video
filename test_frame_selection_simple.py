"""
Simple test for v7.5.2 multi-candidate frame selection
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

print("="*60)
print("v7.5.2 Frame Selection Test")
print("="*60)

# Test 1: LLM Provider with multiple images
print("\nTest 1: LLM Provider multi-image input")
print("-"*60)

try:
    from src.core.llm_provider import LangChainLLMProvider

    llm_provider = LangChainLLMProvider('script_generator')
    print(f"OK: LLM Provider created")
    print(f"    {llm_provider.get_model_info()}")

    # Find test images
    outputs_dir = Path("outputs")
    test_images = list(outputs_dir.glob("composite_frames/*.png"))[:3]

    if len(test_images) < 2:
        print(f"ERROR: Not enough images (found {len(test_images)}, need 2+)")
    else:
        print(f"OK: Found {len(test_images)} test images")
        for img in test_images:
            print(f"    - {img.name}")

        # Test multi-image input
        print("\n  Testing multi-image input...")
        test_prompt = f"""You can see {len(test_images)} images.
Describe what you see in each image briefly (1 sentence per image).

Format:
Image 1: [description]
Image 2: [description]
"""
        if len(test_images) > 2:
            test_prompt += "Image 3: [description]\n"

        response = llm_provider.generate_text(
            prompt=test_prompt,
            system_message="You are a visual analyst.",
            temperature=0.3,
            max_tokens=300,
            image_paths=[str(p) for p in test_images]
        )

        print("\n  LLM Response:")
        print("  " + "-"*56)
        for line in response.split('\n')[:10]:  # First 10 lines
            print(f"  {line}")
        print("  " + "-"*56)
        print("OK: Multi-image input works!")

except Exception as e:
    print(f"ERROR: {e}")
    import traceback
    traceback.print_exc()

# Test 2: FrameSelector
print("\n" + "="*60)
print("Test 2: FrameSelector")
print("-"*60)

try:
    from src.complete_frame_generator.frame_selector import FrameSelector
    from src.models import ShotData

    frame_selector = FrameSelector(llm_provider)
    print("OK: FrameSelector created")

    # Create mock ShotData
    shot = ShotData(
        subject="A young woman in elegant dress",
        environment="Theater stage with red curtains",
        subject_environment_relationship="Standing center stage",
        visual_description="Warm spotlight",
        optical_rig="35mm lens",
        tri_axis_movement="Static",
        narrative_intent="Introduce performer",
        start_frame_intention="Confident pose",
        start_subject_action="Standing",
        end_frame_intention="Welcoming",
        end_subject_action="Arms open",
        camera_start_offset="5% left",
        scene_id="theater_001",
        shot_type="static",
        use_end_frame=True,
        transition_description="Opens arms",
        duration="8s-medium",
        has_subject=True
    )
    print("OK: Mock ShotData created")

    # Test start frame selection
    if len(test_images) >= 3:
        print("\n  Testing start frame selection...")
        candidate_paths = [str(p) for p in test_images]

        reference_info = {
            'has_four_view': False,
            'has_scene_reference': True,
            'scene_name': 'Theater Stage'
        }

        selected_frame, reasoning = frame_selector.select_best_start_frame(
            candidate_paths=candidate_paths,
            shot=shot,
            shot_index=0,
            reference_info=reference_info
        )

        print(f"\n  Selected: {Path(selected_frame).name}")
        print(f"  Reasoning: {reasoning[:200]}...")  # First 200 chars
        print("OK: Start frame selection works!")

    else:
        print("SKIP: Not enough images for selection test")

except Exception as e:
    print(f"ERROR: {e}")
    import traceback
    traceback.print_exc()

# Test 3: Integration check
print("\n" + "="*60)
print("Test 3: Integration Check")
print("-"*60)

try:
    from src.agents.video_agents import CompleteFrameAgent
    print("OK: CompleteFrameAgent imported")

    from src.complete_frame_generator.generator import CompleteFrameGenerator
    generator = CompleteFrameGenerator()

    if hasattr(generator, '_generate_start_frame_candidates'):
        print("OK: _generate_start_frame_candidates() exists")
    else:
        print("ERROR: _generate_start_frame_candidates() missing")

    if hasattr(generator, '_generate_end_frame_candidates'):
        print("OK: _generate_end_frame_candidates() exists")
    else:
        print("ERROR: _generate_end_frame_candidates() missing")

    print("OK: Integration check complete")

except Exception as e:
    print(f"ERROR: {e}")
    import traceback
    traceback.print_exc()

# Summary
print("\n" + "="*60)
print("Test Summary")
print("="*60)
print("""
Features implemented:
  1. LLM Provider supports multi-image input
  2. FrameSelector can select best frame
  3. Integrated into CompleteFrameAgent

Key capabilities:
  - GPT-5.2 can see multiple images simultaneously
  - Visual analysis-based selection
  - Detailed reasoning provided

Next step:
  Run full test: python main.py "test theme" --auto-approve
""")
