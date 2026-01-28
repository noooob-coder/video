"""
Test API Connection
"""
import os
import requests
from dotenv import load_dotenv

load_dotenv()

def test_openai_api():
    """Test OpenAI API (gpt-5.2)"""
    print("=" * 60)
    print("Testing OpenAI API (gpt-5.2)")
    print("=" * 60)

    api_key = os.getenv("OPENAI_API_KEY")
    base_url = "https://ai.t8star.cn/v1"

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }

    payload = {
        "model": "gpt-5.2",
        "messages": [
            {"role": "user", "content": "Say 'Hello, API is working!'"}
        ],
        "max_tokens": 50,
        "temperature": 0.7
    }

    try:
        print(f"Request URL: {base_url}/chat/completions")
        print(f"Model: {payload['model']}")
        print(f"API Key: {api_key[:20]}...")
        print()

        response = requests.post(
            f"{base_url}/chat/completions",
            headers=headers,
            json=payload,
            timeout=30
        )

        print(f"Status Code: {response.status_code}")
        print(f"Response Headers: {dict(response.headers)}")
        print()

        if response.status_code == 200:
            result = response.json()
            print("[OK] API call successful!")
            print(f"Response: {result.get('choices', [{}])[0].get('message', {}).get('content', 'N/A')}")
            return True
        else:
            print(f"[FAIL] API call failed!")
            print(f"Response: {response.text}")
            return False

    except requests.exceptions.Timeout:
        print("[FAIL] Request timeout")
        return False
    except requests.exceptions.ConnectionError as e:
        print(f"[FAIL] Connection error: {e}")
        return False
    except Exception as e:
        print(f"[FAIL] Unknown error: {e}")
        return False


def test_nanobanana_api():
    """Test Nano-banana API (Image Generation)"""
    print("\n" + "=" * 60)
    print("Testing Nano-banana API (Image Generation)")
    print("=" * 60)

    api_key = os.getenv("NANOBANANA_API_KEY")
    base_url = "https://ai.t8star.cn/v1"

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }

    payload = {
        "model": "nano-banana-2-4k",
        "prompt": "A simple red apple on a white background",
        "n": 1,
        "size": "1024x1024"
    }

    try:
        print(f"Request URL: {base_url}/images/generations")
        print(f"Model: {payload['model']}")
        print(f"API Key: {api_key[:20]}...")
        print()

        response = requests.post(
            f"{base_url}/images/generations",
            headers=headers,
            json=payload,
            timeout=60
        )

        print(f"Status Code: {response.status_code}")
        print(f"Response Headers: {dict(response.headers)}")
        print()

        if response.status_code == 200:
            result = response.json()
            print("[OK] API call successful!")
            print(f"Image URL: {result.get('data', [{}])[0].get('url', 'N/A')[:100]}...")
            return True
        else:
            print(f"[FAIL] API call failed!")
            print(f"Response: {response.text}")
            return False

    except requests.exceptions.Timeout:
        print("[FAIL] Request timeout")
        return False
    except requests.exceptions.ConnectionError as e:
        print(f"[FAIL] Connection error: {e}")
        return False
    except Exception as e:
        print(f"[FAIL] Unknown error: {e}")
        return False


def test_veo_api():
    """Test Veo API (Video Generation)"""
    print("\n" + "=" * 60)
    print("Testing Veo API (Video Generation)")
    print("=" * 60)

    api_key = os.getenv("OPENAI_API_KEY")
    base_url = "https://ai.t8star.cn/v2"

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }

    # Note: This only tests connectivity, won't actually generate video
    print(f"Request URL: {base_url}/videos/generations")
    print(f"API Key: {api_key[:20]}...")
    print("Note: Only testing endpoint accessibility, won't generate video")
    print()

    try:
        # Send minimal request to test endpoint
        response = requests.post(
            f"{base_url}/videos/generations",
            headers=headers,
            json={"model": "veo3.1-pro", "prompt": "test"},
            timeout=10
        )

        print(f"Status Code: {response.status_code}")
        print(f"Response: {response.text[:200]}...")

        if response.status_code in [200, 400, 422]:  # 400/422 means endpoint exists but params wrong
            print("[OK] Veo API endpoint accessible")
            return True
        else:
            print(f"[FAIL] Veo API endpoint returned abnormal status")
            return False

    except requests.exceptions.Timeout:
        print("[FAIL] Request timeout")
        return False
    except requests.exceptions.ConnectionError as e:
        print(f"[FAIL] Connection error: {e}")
        return False
    except Exception as e:
        print(f"[FAIL] Unknown error: {e}")
        return False


if __name__ == "__main__":
    print("\nStarting API connection diagnostics...\n")

    results = {
        "OpenAI (gpt-5.2)": test_openai_api(),
        "Nano-banana (Image)": test_nanobanana_api(),
        "Veo (Video)": test_veo_api()
    }

    print("\n" + "=" * 60)
    print("Diagnostic Results Summary")
    print("=" * 60)
    for api_name, success in results.items():
        status = "[OK]" if success else "[FAIL]"
        print(f"{api_name}: {status}")

    if all(results.values()):
        print("\n[OK] All API connections working")
    else:
        print("\n[FAIL] Some API connections failed. Please check:")
        print("  1. API keys are correct")
        print("  2. Network connection is stable")
        print("  3. API service is available")
        print("  4. base_url is correct")
