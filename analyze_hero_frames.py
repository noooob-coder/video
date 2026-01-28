"""
Analyze Hero Frames Logical Consistency
"""
import os
from pathlib import Path
from PIL import Image
import json

def analyze_hero_frames():
    """Analyze hero frame images"""
    hero_frames_dir = Path("outputs/keyframes/hero_frames")

    if not hero_frames_dir.exists():
        print("Hero frames directory does not exist")
        return

    # Get all images
    frames = sorted(hero_frames_dir.glob("*.png"))

    print("=" * 80)
    print("Hero Frames Analysis Report")
    print("=" * 80)
    print()

    # Group by shot
    shots = {}
    for frame in frames:
        # Extract shot number from filename like: 20260128_150416_shot_01_start.png
        parts = frame.stem.split("_")
        if len(parts) >= 5:
            # parts[2] = "shot", parts[3] = "01", parts[4] = "start" or "end"
            shot_num = f"{parts[2]}_{parts[3]}"  # "shot_01"
            frame_type = parts[4]  # "start" or "end"

            if shot_num not in shots:
                shots[shot_num] = {}

            shots[shot_num][frame_type] = frame

    # Analyze each shot
    for shot_num in sorted(shots.keys()):
        shot_data = shots[shot_num]
        # Extract shot number (shot_01 -> 1, shot_02 -> 2)
        shot_number = int(shot_num.split("_")[1].lstrip("0") or "1")

        print(f"Shot {shot_number}:")
        print("-" * 80)

        # Check if start and end frames exist
        has_start = 'start' in shot_data
        has_end = 'end' in shot_data

        if has_start:
            start_frame = shot_data['start']
            start_img = Image.open(start_frame)
            print(f"  Start Frame: {start_frame.name}")
            print(f"    Size: {start_img.size}")
            print(f"    Mode: {start_img.mode}")
            print(f"    File Size: {start_frame.stat().st_size / 1024 / 1024:.2f} MB")
        else:
            print(f"  [WARNING] Missing start frame")

        if has_end:
            end_frame = shot_data['end']
            end_img = Image.open(end_frame)
            print(f"  End Frame: {end_frame.name}")
            print(f"    Size: {end_img.size}")
            print(f"    Mode: {end_img.mode}")
            print(f"    File Size: {end_frame.stat().st_size / 1024 / 1024:.2f} MB")
        else:
            print(f"  [WARNING] Missing end frame")

        # Check continuity (end frame should be similar to next shot's start frame)
        if has_end and shot_number < 9:
            next_shot_num = f"shot{shot_number + 1:02d}"
            if next_shot_num in shots and 'start' in shots[next_shot_num]:
                print(f"  [OK] Next shot has start frame, can check continuity")
            else:
                print(f"  [WARNING] Next shot missing start frame, cannot check continuity")

        print()

    # Summary
    print("=" * 80)
    print("Summary:")
    print("=" * 80)
    total_shots = len(shots)
    complete_shots = sum(1 for s in shots.values() if 'start' in s and 'end' in s)
    print(f"Total Shots: {total_shots}")
    print(f"Complete Shots (with start and end frames): {complete_shots}")
    print(f"Incomplete Shots: {total_shots - complete_shots}")

    # Check file size anomalies
    print()
    print("File Size Analysis:")
    all_sizes = []
    for shot_data in shots.values():
        for frame_path in shot_data.values():
            size_mb = frame_path.stat().st_size / 1024 / 1024
            all_sizes.append((frame_path.name, size_mb))

    avg_size = sum(s[1] for s in all_sizes) / len(all_sizes)
    print(f"  Average File Size: {avg_size:.2f} MB")
    print(f"  Largest File: {max(all_sizes, key=lambda x: x[1])[0]} ({max(all_sizes, key=lambda x: x[1])[1]:.2f} MB)")
    print(f"  Smallest File: {min(all_sizes, key=lambda x: x[1])[0]} ({min(all_sizes, key=lambda x: x[1])[1]:.2f} MB)")

    # Check abnormally large files
    print()
    print("Abnormally Large Files (exceeding average by 20%):")
    for name, size in all_sizes:
        if size > avg_size * 1.2:
            print(f"  [WARNING] {name}: {size:.2f} MB (exceeds average by {(size/avg_size - 1)*100:.1f}%)")

if __name__ == "__main__":
    analyze_hero_frames()
