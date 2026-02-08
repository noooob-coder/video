#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""测试 f-string 语法"""

def test_method():
    min_shots = 5
    max_shots = 12

    # 测试包含 JSON 示例的 f-string
    result = f"""
Test {min_shots}-{max_shots} shots.

```json
{{
  "shots": [
    {{
      "shot_number": 1,
      "scene_id": "scene_a",
      "subject": {{
        "description": "A young pianist",
        "type": "human",
        "has_subject": true
      }},
      "environment": {{
        "location_type": "backstage"
      }}
    }}
  ]
}}
```

End of test.
"""
    return result

if __name__ == "__main__":
    print(test_method())
    print("Test passed!")
