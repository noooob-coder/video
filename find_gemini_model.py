"""
查找正确的 Gemini 图像生成模型名称
"""
import os
import sys
from dotenv import load_dotenv
import httpx
import json

# 设置输出编码
if sys.platform == 'win32':
    import codecs
    sys.stdout = codecs.getwriter('utf-8')(sys.stdout.buffer, 'strict')

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
base_url = "https://api.qingyuntop.top/v1"

print("="*70)
print("查找 Gemini 相关的图像生成模型")
print("="*70)

url = f"{base_url}/models"
headers = {"Authorization": f"Bearer {api_key}"}

try:
    with httpx.Client(timeout=30.0) as client:
        response = client.get(url, headers=headers)

        if response.status_code == 200:
            result = response.json()

            if "data" in result:
                print(f"\n找到 {len(result['data'])} 个模型\n")

                # 查找包含 gemini 的模型
                gemini_models = []
                for model in result["data"]:
                    model_id = model.get("id", "")
                    if "gemini" in model_id.lower():
                        gemini_models.append(model_id)

                if gemini_models:
                    print(f"找到 {len(gemini_models)} 个 Gemini 相关模型:")
                    print("="*70)
                    for i, model_id in enumerate(gemini_models, 1):
                        print(f"{i}. {model_id}")
                else:
                    print("❌ 未找到包含 'gemini' 的模型")
                    print("\n建议使用以下图像生成模型:")
                    print("="*70)

                    # 列出所有图像相关的模型
                    image_models = []
                    for model in result["data"]:
                        model_id = model.get("id", "")
                        if "image" in model_id.lower():
                            image_models.append(model_id)

                    # 显示前20个图像模型
                    for i, model_id in enumerate(image_models[:20], 1):
                        print(f"{i}. {model_id}")

                    if len(image_models) > 20:
                        print(f"\n... 还有 {len(image_models) - 20} 个图像模型")

        else:
            print(f"❌ 请求失败: {response.text}")

except Exception as e:
    print(f"❌ 错误: {e}")
    import traceback
    traceback.print_exc()
