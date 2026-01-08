"""清理历史分镜文件"""
import os
import shutil
from pathlib import Path

def cleanup_storyboards():
    """清理storyboards目录中的历史文件"""
    storyboards_dir = Path("outputs/storyboards")
    
    if storyboards_dir.exists():
        files = list(storyboards_dir.glob("*.png"))
        print(f"发现 {len(files)} 个历史分镜文件:")
        
        for file in files:
            print(f"  - {file.name}")
        
        if files:
            confirm = input(f"\n是否删除这 {len(files)} 个历史分镜文件? (y/N): ")
            if confirm.lower() == 'y':
                for file in files:
                    file.unlink()
                    print(f"✓ 已删除: {file.name}")
                print(f"\n✓ 清理完成！删除了 {len(files)} 个文件")
            else:
                print("取消删除")
        else:
            print("没有找到分镜文件")
    else:
        print("storyboards目录不存在")

if __name__ == "__main__":
    cleanup_storyboards()