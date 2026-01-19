"""
智能九宫格分割工具
结合视觉大模型和OpenCV实现自适应分割
"""
import cv2
import numpy as np
from PIL import Image
from pathlib import Path
from typing import List, Tuple, Optional
import json


class GridSplitter:
    """智能九宫格分割器"""
    
    def __init__(self, vision_model_client=None):
        """
        初始化分割器
        
        Args:
            vision_model_client: 视觉大模型客户端（可选）
        """
        self.vision_model = vision_model_client
    
    def split_grid(self, image_path: str, output_dir: str) -> List[str]:
        """
        智能分割九宫格
        
        Args:
            image_path: 九宫格图片路径
            output_dir: 输出目录
            
        Returns:
            List[str]: 9张分割后的图片路径
        """
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # 方法1: 尝试使用视觉大模型识别
        grid_lines = None
        if self.vision_model:
            try:
                grid_lines = self._detect_with_vision_model(image_path)
                print("    ✓ 使用视觉大模型识别分割线")
            except Exception as e:
                print(f"    ⚠ 视觉模型识别失败: {e}")
        
        # 方法2: 使用OpenCV边缘检测
        if not grid_lines:
            try:
                grid_lines = self._detect_with_opencv(image_path)
                print("    ✓ 使用OpenCV检测分割线")
            except Exception as e:
                print(f"    ⚠ OpenCV检测失败: {e}")
        
        # 方法3: 使用颜色聚类检测分割线
        if not grid_lines:
            try:
                grid_lines = self._detect_with_color_clustering(image_path)
                print("    ✓ 使用颜色聚类检测分割线")
            except Exception as e:
                print(f"    ⚠ 颜色聚类检测失败: {e}")
        
        # 方法4: 回退到智能等分（基于内容密度）
        if not grid_lines:
            grid_lines = self._smart_equal_split(image_path)
            print("    ⚠ 使用智能等分方案")
        
        # 执行分割
        return self._crop_panels(image_path, grid_lines, output_dir)
    
    def _detect_with_vision_model(self, image_path: str) -> dict:
        """使用视觉大模型检测分割线"""
        if not self.vision_model:
            raise ValueError("未提供视觉模型客户端")
        
        prompt = """Analyze this 3x3 storyboard grid and identify the grid lines.

The image contains 9 panels arranged in a 3x3 grid. Please identify:
1. The Y-coordinates (in pixels from top) of the 2 HORIZONTAL lines separating the 3 rows
2. The X-coordinates (in pixels from left) of the 2 VERTICAL lines separating the 3 columns

Return ONLY a JSON object in this exact format:
{
    "horizontal_lines": [y1, y2],
    "vertical_lines": [x1, x2],
    "image_width": width,
    "image_height": height
}

Be precise with pixel coordinates. The lines should divide the image into roughly equal thirds."""
        
        response = self.vision_model.analyze_image(image_path, prompt)
        return json.loads(response)
    
    def _detect_with_opencv(self, image_path: str) -> dict:
        """使用OpenCV纯视觉检测分割线（不依赖硬编码比例）"""
        img = cv2.imread(image_path)
        height, width = img.shape[:2]
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        
        # 边缘检测
        edges = cv2.Canny(gray, 30, 100, apertureSize=3)
        
        # 形态学操作增强线条
        kernel = np.ones((3, 3), np.uint8)
        edges = cv2.dilate(edges, kernel, iterations=1)
        
        # Hough直线检测 - 检测所有可能的直线
        lines = cv2.HoughLinesP(
            edges, 
            rho=1, 
            theta=np.pi/180, 
            threshold=int(min(width, height) * 0.3),
            minLineLength=int(min(width, height) * 0.5),
            maxLineGap=20
        )
        
        if lines is None:
            raise ValueError("未检测到分割线")
        
        # 收集所有水平线和垂直线
        horizontal_lines = []
        vertical_lines = []
        
        for line in lines:
            x1, y1, x2, y2 = line[0]
            
            # 计算线条长度和角度
            length = np.sqrt((x2-x1)**2 + (y2-y1)**2)
            angle = np.abs(np.arctan2(y2 - y1, x2 - x1) * 180 / np.pi)
            
            # 水平线：角度接近0或180，且长度足够长
            if (angle < 10 or angle > 170) and length > width * 0.5:
                y_avg = (y1 + y2) // 2
                # 排除图片边缘的线
                if height * 0.1 < y_avg < height * 0.9:
                    horizontal_lines.append({
                        'position': y_avg,
                        'length': length,
                        'strength': length / width  # 线条强度（相对长度）
                    })
            
            # 垂直线：角度接近90，且长度足够长
            elif 80 < angle < 100 and length > height * 0.5:
                x_avg = (x1 + x2) // 2
                # 排除图片边缘的线
                if width * 0.1 < x_avg < width * 0.9:
                    vertical_lines.append({
                        'position': x_avg,
                        'length': length,
                        'strength': length / height  # 线条强度（相对长度）
                    })
        
        if not horizontal_lines or not vertical_lines:
            raise ValueError("未检测到足够的分割线")
        
        # 聚类相近的线条（基于位置）
        h_clusters = self._cluster_lines_advanced(horizontal_lines, height * 0.05)
        v_clusters = self._cluster_lines_advanced(vertical_lines, width * 0.05)
        
        # 从聚类中选择最强的线条（基于线条强度和数量）
        h_selected = self._select_strongest_lines(h_clusters, 2)
        v_selected = self._select_strongest_lines(v_clusters, 2)
        
        if len(h_selected) < 2 or len(v_selected) < 2:
            raise ValueError(f"检测到的分割线不足: H={len(h_selected)}, V={len(v_selected)}")
        
        return {
            'horizontal_lines': sorted(h_selected),
            'vertical_lines': sorted(v_selected),
            'image_width': width,
            'image_height': height
        }
    
    def _detect_with_color_clustering(self, image_path: str) -> dict:
        """使用颜色聚类检测分割线（检测网格线颜色）"""
        img = cv2.imread(image_path)
        height, width = img.shape[:2]
        
        # 转换到HSV空间
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        
        # 检测黑色/灰色/白色线条（常见的网格线颜色）
        # 黑色线
        lower_black = np.array([0, 0, 0])
        upper_black = np.array([180, 255, 50])
        mask_black = cv2.inRange(hsv, lower_black, upper_black)
        
        # 白色线
        lower_white = np.array([0, 0, 200])
        upper_white = np.array([180, 30, 255])
        mask_white = cv2.inRange(hsv, lower_white, upper_white)
        
        # 合并mask
        mask = cv2.bitwise_or(mask_black, mask_white)
        
        # 水平投影（检测水平线）
        h_projection = np.sum(mask, axis=1)
        h_peaks = self._find_peaks(h_projection, height=width * 0.3)
        
        # 垂直投影（检测垂直线）
        v_projection = np.sum(mask, axis=0)
        v_peaks = self._find_peaks(v_projection, height=height * 0.3)
        
        if len(h_peaks) < 2 or len(v_peaks) < 2:
            raise ValueError("颜色聚类未检测到足够的分割线")
        
        return {
            'horizontal_lines': sorted(h_peaks)[:2],
            'vertical_lines': sorted(v_peaks)[:2],
            'image_width': width,
            'image_height': height
        }
    
    def _smart_equal_split(self, image_path: str) -> dict:
        """智能等分（基于内容密度微调）"""
        img = cv2.imread(image_path)
        height, width = img.shape[:2]
        
        # 基础等分位置
        h_base = [height // 3, 2 * height // 3]
        v_base = [width // 3, 2 * width // 3]
        
        # 在基础位置附近寻找内容密度最低的位置（最佳分割点）
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        edges = cv2.Canny(gray, 50, 150)
        
        # 微调水平线
        h_lines = []
        for h in h_base:
            search_range = range(max(0, h - 20), min(height, h + 20))
            densities = [np.sum(edges[y, :]) for y in search_range]
            best_y = search_range[np.argmin(densities)]
            h_lines.append(best_y)
        
        # 微调垂直线
        v_lines = []
        for v in v_base:
            search_range = range(max(0, v - 20), min(width, v + 20))
            densities = [np.sum(edges[:, x]) for x in search_range]
            best_x = search_range[np.argmin(densities)]
            v_lines.append(best_x)
        
        return {
            'horizontal_lines': h_lines,
            'vertical_lines': v_lines,
            'image_width': width,
            'image_height': height
        }
    
    def _cluster_lines(self, lines: List[int], threshold: float) -> List[int]:
        """聚类相近的线条（简单版本，用于兼容）"""
        if not lines:
            return []
        
        lines = sorted(lines)
        clusters = []
        current_cluster = [lines[0]]
        
        for line in lines[1:]:
            if line - current_cluster[-1] < threshold:
                current_cluster.append(line)
            else:
                clusters.append(int(np.mean(current_cluster)))
                current_cluster = [line]
        
        clusters.append(int(np.mean(current_cluster)))
        return clusters
    
    def _cluster_lines_advanced(self, lines: List[dict], threshold: float) -> List[dict]:
        """
        高级线条聚类（基于位置和强度）
        
        Args:
            lines: 线条列表，每个元素包含 {'position', 'length', 'strength'}
            threshold: 聚类距离阈值
            
        Returns:
            聚类结果，每个聚类包含平均位置和总强度
        """
        if not lines:
            return []
        
        # 按位置排序
        lines = sorted(lines, key=lambda x: x['position'])
        
        clusters = []
        current_cluster = [lines[0]]
        
        for line in lines[1:]:
            # 如果位置接近，加入当前聚类
            if line['position'] - current_cluster[-1]['position'] < threshold:
                current_cluster.append(line)
            else:
                # 计算聚类的平均位置和总强度
                avg_position = int(np.mean([l['position'] for l in current_cluster]))
                total_strength = sum([l['strength'] for l in current_cluster])
                cluster_size = len(current_cluster)
                
                clusters.append({
                    'position': avg_position,
                    'strength': total_strength,
                    'count': cluster_size,
                    'score': total_strength * cluster_size  # 综合评分
                })
                
                current_cluster = [line]
        
        # 处理最后一个聚类
        avg_position = int(np.mean([l['position'] for l in current_cluster]))
        total_strength = sum([l['strength'] for l in current_cluster])
        cluster_size = len(current_cluster)
        
        clusters.append({
            'position': avg_position,
            'strength': total_strength,
            'count': cluster_size,
            'score': total_strength * cluster_size
        })
        
        return clusters
    
    def _select_strongest_lines(self, clusters: List[dict], n: int) -> List[int]:
        """
        从聚类中选择最强的n条线（基于综合评分）
        
        Args:
            clusters: 聚类列表
            n: 需要选择的线条数量
            
        Returns:
            选中的线条位置列表
        """
        if len(clusters) <= n:
            return [c['position'] for c in clusters]
        
        # 按综合评分排序（强度 × 数量）
        clusters_sorted = sorted(clusters, key=lambda x: x['score'], reverse=True)
        
        # 选择评分最高的n条线
        selected = clusters_sorted[:n]
        
        # 按位置排序返回
        return sorted([c['position'] for c in selected])
    
    def _select_strongest_lines(self, clusters: List[dict], n: int) -> List[int]:
        """
        从聚类中选择最强的n条线（基于综合评分）
        
        Args:
            clusters: 聚类列表
            n: 需要选择的线条数量
            
        Returns:
            选中的线条位置列表
        """
        if len(clusters) <= n:
            return [c['position'] for c in clusters]
        
        # 按综合评分排序（强度 × 数量）
        clusters_sorted = sorted(clusters, key=lambda x: x['score'], reverse=True)
        
        # 选择评分最高的n条线
        selected = clusters_sorted[:n]
        
        # 按位置排序返回
        return sorted([c['position'] for c in selected])
    
    def _find_peaks(self, projection: np.ndarray, height: float) -> List[int]:
        """在投影中找到峰值"""
        try:
            from scipy.signal import find_peaks
            peaks, _ = find_peaks(projection, height=height, distance=len(projection)//5)
            return peaks.tolist()
        except ImportError:
            # 如果scipy不可用，使用简单的峰值检测
            peaks = []
            threshold = height
            for i in range(1, len(projection) - 1):
                if projection[i] > threshold:
                    if projection[i] > projection[i-1] and projection[i] > projection[i+1]:
                        peaks.append(i)
            return peaks
    
    def _crop_panels(self, image_path: str, grid_lines: dict, output_dir: Path) -> List[str]:
        """根据分割线裁剪9个panel"""
        img = Image.open(image_path)
        
        h_lines = [0] + grid_lines['horizontal_lines'] + [grid_lines['image_height']]
        v_lines = [0] + grid_lines['vertical_lines'] + [grid_lines['image_width']]
        
        output_paths = []
        panel_num = 1
        
        for i in range(3):
            for j in range(3):
                # 裁剪区域
                left = v_lines[j]
                upper = h_lines[i]
                right = v_lines[j + 1]
                lower = h_lines[i + 1]
                
                panel = img.crop((left, upper, right, lower))
                
                # 保存
                output_path = output_dir / f"panel_{panel_num:02d}.png"
                panel.save(output_path)
                output_paths.append(str(output_path))
                
                print(f"      ✓ Panel {panel_num}: ({left},{upper}) -> ({right},{lower})")
                panel_num += 1
        
        return output_paths
