# 九宫格智能分割技术方案

## 问题背景

大模型生成的九宫格图片不一定按照固定比例分布，硬编码的等分切割会导致：
- 切割位置不准确，切到内容边缘
- 分割线可能有粗细变化
- 九个panel的大小可能不完全一致

## 技术方案对比

### 1. 视觉大模型识别（最智能）

**原理**: 使用 GPT-4V、Claude Vision 等多模态大模型直接理解图片内容，识别分割线位置

**优点**:
- 理解能力最强，能识别各种风格的九宫格
- 不受分割线颜色、粗细影响
- 可以处理不规则布局

**缺点**:
- 需要调用 API，有成本
- 响应速度较慢（1-3秒）
- 依赖外部服务

**适用场景**: 对精度要求极高，且可以接受 API 成本的场景

**实现示例**:
```python
prompt = """识别这张3x3九宫格的分割线位置，返回JSON:
{
    "horizontal_lines": [y1, y2],
    "vertical_lines": [x1, x2]
}"""
response = gpt4v.analyze(image, prompt)
```

### 2. OpenCV 边缘检测 + Hough 直线检测（推荐）

**原理**: 
1. Canny 边缘检测找到所有边缘
2. Hough 变换检测直线
3. 筛选出水平和垂直的主要分割线

**优点**:
- 完全本地化，无需 API
- 速度快（<100ms）
- 对清晰的分割线效果很好
- 免费开源

**缺点**:
- 对模糊或不明显的分割线效果较差
- 需要调参（阈值、最小线长等）
- 可能受背景干扰

**适用场景**: 分割线清晰的九宫格，追求速度和成本的场景

**关键参数**:
```python
edges = cv2.Canny(gray, 30, 100)  # 边缘检测阈值
lines = cv2.HoughLinesP(
    edges,
    threshold=int(min(width, height) * 0.3),  # 投票阈值
    minLineLength=int(min(width, height) * 0.5),  # 最小线长
    maxLineGap=20  # 最大间隙
)
```

### 3. 颜色聚类检测（适合有色分割线）

**原理**:
1. 在 HSV 空间检测特定颜色（黑/白/灰）
2. 水平和垂直投影找到线条密集区域
3. 峰值检测确定分割线位置

**优点**:
- 对有明显颜色的分割线效果好
- 本地化，速度快
- 不受边缘复杂度影响

**缺点**:
- 需要预设分割线颜色范围
- 对无分割线或分割线颜色不明显的情况无效

**适用场景**: 分割线有明显颜色特征的九宫格

### 4. 智能等分 + 内容密度微调（兜底方案）

**原理**:
1. 先按 1/3 位置等分
2. 在等分位置附近搜索内容密度最低的位置
3. 选择边缘最少的位置作为最佳分割点

**优点**:
- 永远有结果，不会失败
- 对规则布局效果接近完美
- 速度快，逻辑简单

**缺点**:
- 对不规则布局效果较差
- 精度不如其他方法

**适用场景**: 作为其他方法失败时的兜底方案

## 推荐实现策略：多级回退

```python
class GridSplitter:
    def split_grid(self, image_path):
        # 优先级1: 视觉大模型（如果配置了）
        if self.vision_model:
            try:
                return self._detect_with_vision_model(image_path)
            except:
                pass
        
        # 优先级2: OpenCV边缘检测
        try:
            return self._detect_with_opencv(image_path)
        except:
            pass
        
        # 优先级3: 颜色聚类
        try:
            return self._detect_with_color_clustering(image_path)
        except:
            pass
        
        # 优先级4: 智能等分（兜底）
        return self._smart_equal_split(image_path)
```

## 性能对比

| 方法 | 速度 | 精度 | 成本 | 鲁棒性 |
|------|------|------|------|--------|
| 视觉大模型 | ⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐ | ⭐⭐⭐⭐⭐ |
| OpenCV边缘检测 | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐⭐ |
| 颜色聚类 | ⭐⭐⭐⭐⭐ | ⭐⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐ |
| 智能等分 | ⭐⭐⭐⭐⭐ | ⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ |

## 使用建议

1. **开发测试阶段**: 使用 OpenCV 边缘检测，快速迭代
2. **生产环境**: 配置视觉大模型作为主要方案，OpenCV 作为备用
3. **离线场景**: 使用 OpenCV + 智能等分的组合
4. **高精度要求**: 使用视觉大模型，并人工审核结果

## 未来优化方向

1. **训练专用 YOLO 模型**: 收集九宫格数据集，训练专门的panel检测模型
2. **SAM 分割**: 使用 Segment Anything Model 进行语义分割
3. **深度学习分类**: 训练一个分类器判断切割位置是否准确
4. **自适应参数调优**: 根据图片特征自动调整检测参数

## 相关文件

- 实现: `src/utils/grid_splitter.py`
- 测试: `test_code/test_grid_splitter.py`
- 集成: `src/simplified_grid_generator/generator.py`
