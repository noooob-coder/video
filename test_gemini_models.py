"""
测试不同的 Gemini 模型名称
"""
import os
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
base_url = "https://api.qingyuntop.top"

# 可能的模型名称
model_names = [
    "gemini-3-pro-image-preview",
    "gemini-3-pro-image",
    "gemini-pro-image",
    "gemini-image-preview",
    "gemini-3-image-preview",
    "gemini-3-pro",
    "gemini-pro",
    "imagen-3",
    "imagen-3-fast"
]

print("=" * 70)
print("测试不同的 Gemini 模型名称")
print("=" * 70)
print(f"API Key: {api_key[:20]}...")
print(f"Base URL: {base_url}")
print()

test_prompt = "A beautiful sunset over mountains"

for i, model in enumerate(model_names, 1):
    print(f"\n[测试 {i}/{len(model_names)}] 模型: {model}")
    print("-" * 70)

    try:
        client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                base_url=base_url,
                timeout=60000
            )
        )

        contents = [
            types.Content(
                role="user",
                parts=[types.Part.from_text(text=test_prompt)]
            )
        ]

        config = types.GenerateContentConfig(
            response_modalities=["IMAGE", "TEXT"],
            image_config=types.ImageConfig(image_size="2K")
        )

        print(f"  [1] 调用模型...")
        response = client.models.generate_content(
            model=model,
            contents=contents,
            config=config
        )

        print(f"  [SUCCESS] 模型 {model} 可用!")
        print(f"  响应: {str(response)[:200]}")
        break

    except Exception as e:
        error_msg = str(e)
        print(f"  [FAILED] 模型不可用")

        if "No available channels" in error_msg:
            print(f"  原因: 没有可用通道")
        elif "404" in error_msg or "not found" in error_msg.lower():
            print(f"  原因: 模型不存在")
        elif "503" in error_msg:
            print(f"  原因: 服务不可用")
        else:
            print(f"  错误: {error_msg[:150]}")

print("\n" + "=" * 70)
print("测试完成")
print("=" * 70)
