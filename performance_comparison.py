#!/usr/bin/env python3
"""
性能比较脚本 - 比较不同转换策略的性能
"""

import time
import psutil
import os
from pathlib import Path
import tempfile
import shutil
import json
from typing import Dict, List, Tuple
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image
import cProfile
import pstats
import io

# 导入我们的转换器
from optimized_converter import OptimizedHEIFConverter
from memory_optimized_converter import MemoryOptimizedConverter

class PerformanceComparator:
    """性能比较器"""
    
    def __init__(self):
        self.results = {}
        self.test_data_dir = None
        
    def create_test_data(self, num_files: int = 50, sizes: List[Tuple[int, int]] = None) -> Path:
        """
        创建测试数据
        
        Args:
            num_files: 测试文件数量
            sizes: 图片尺寸列表 [(宽, 高), ...]
            
        Returns:
            测试数据目录路径
        """
        if sizes is None:
            sizes = [(1920, 1080), (2560, 1440), (3840, 2160)]  # 1080p, 2K, 4K
        
        # 创建临时目录
        self.test_data_dir = Path(tempfile.mkdtemp(prefix="heif_test_"))
        
        print(f"创建测试数据: {num_files} 个文件在 {self.test_data_dir}")
        
        # 创建测试图片
        for i in range(num_files):
            width, height = sizes[i % len(sizes)]
            
            # 创建随机图像
            img_array = np.random.randint(0, 255, (height, width, 3), dtype=np.uint8)
            
            # 保存为JPEG
            img_path = self.test_data_dir / f"test_image_{i:03d}.jpg"
            
            # 使用PIL创建和保存图片
            img = Image.fromarray(img_array, 'RGB')
            
            # 添加一些变化使图片更真实
            if i % 3 == 0:
                # 添加一些渐变
                gradient = np.linspace(0, 1, width)
                img_array[:, :, 0] = (gradient * 255).astype(np.uint8)
                img = Image.fromarray(img_array, 'RGB')
            
            img.save(img_path, 'JPEG', quality=95)
            
            if i % 10 == 0:
                print(f"已创建 {i+1}/{num_files} 个测试文件")
        
        print(f"测试数据创建完成: {self.test_data_dir}")
        return self.test_data_dir
    
    def profile_function(self, func, *args, **kwargs) -> Dict[str, any]:
        """
        分析函数性能
        
        Args:
            func: 要分析的函数
            *args, **kwargs: 函数参数
            
        Returns:
            性能分析结果
        """
        # 性能分析
        pr = cProfile.Profile()
        start_time = time.time()
        start_memory = psutil.Process().memory_info().rss
        
        # 运行函数
        pr.enable()
        result = func(*args, **kwargs)
        pr.disable()
        
        end_time = time.time()
        end_memory = psutil.Process().memory_info().rss
        
        # 获取性能统计
        s = io.StringIO()
        ps = pstats.Stats(pr, stream=s).sort_stats('cumulative')
        ps.print_stats(10)  # 只显示前10个最耗时的函数
        
        return {
            'execution_time': end_time - start_time,
            'memory_used': end_memory - start_memory,
            'peak_memory': max(start_memory, end_memory),
            'profile_output': s.getvalue(),
            'result': result
        }
    
    def test_original_method(self, src_dir: Path, dst_dir: Path) -> Dict[str, any]:
        """测试原始方法"""
        print("测试原始方法...")
        
        # 导入原始方法
        def original_batch_convert(src_root: str, dst_root: str, quality: int = 90):
            from PIL import Image
            from pillow_heif import register_heif_opener
            register_heif_opener()
            
            src_root, dst_root = Path(src_root), Path(dst_root)
            processed = failed = 0
            
            for p in src_root.rglob("*"):
                if not p.is_file() or p.suffix.lower() not in (".jpg", ".jpeg"):
                    continue
                rel = p.relative_to(src_root)
                out = dst_root / rel.with_suffix(".heif")
                try:
                    # 单文件转换逻辑
                    with Image.open(p) as im:
                        if im.mode in ("RGBA", "LA", "P"):
                            im = im.convert("RGB")
                        exif_bytes = im.info.get("exif")
                        out.parent.mkdir(parents=True, exist_ok=True)
                        im.save(out, format="HEIF", quality=quality, exif=exif_bytes)
                    
                    src_stat = p.stat()
                    os.utime(out, times=(src_stat.st_atime, src_stat.st_mtime))
                    processed += 1
                except Exception as e:
                    failed += 1
            
            return {'processed': processed, 'failed': failed}
        
        return self.profile_function(original_batch_convert, str(src_dir), str(dst_dir))
    
    def test_multiprocess_method(self, src_dir: Path, dst_dir: Path) -> Dict[str, any]:
        """测试多进程方法"""
        print("测试多进程方法...")
        
        converter = OptimizedHEIFConverter(quality=90, max_workers=4)
        
        def multiprocess_convert():
            return converter.convert_batch_multiprocess(src_dir, dst_dir)
        
        return self.profile_function(multiprocess_convert)
    
    def test_threaded_method(self, src_dir: Path, dst_dir: Path) -> Dict[str, any]:
        """测试多线程方法"""
        print("测试多线程方法...")
        
        converter = OptimizedHEIFConverter(quality=90, max_workers=4)
        
        def threaded_convert():
            return converter.convert_batch_threaded(src_dir, dst_dir)
        
        return self.profile_function(threaded_convert)
    
    def test_memory_optimized_method(self, src_dir: Path, dst_dir: Path) -> Dict[str, any]:
        """测试内存优化方法"""
        print("测试内存优化方法...")
        
        converter = MemoryOptimizedConverter(quality=90, memory_limit_gb=1.0)
        
        def memory_optimized_convert():
            return converter.convert_batch_memory_safe(src_dir, dst_dir, max_concurrent=2)
        
        return self.profile_function(memory_optimized_convert)
    
    def run_comparison(self, num_files: int = 30) -> Dict[str, any]:
        """
        运行完整的性能比较
        
        Args:
            num_files: 测试文件数量
            
        Returns:
            比较结果
        """
        print(f"开始性能比较，测试文件数: {num_files}")
        
        # 创建测试数据
        test_data_dir = self.create_test_data(num_files)
        
        # 创建输出目录
        output_dirs = {
            'original': test_data_dir.parent / "output_original",
            'multiprocess': test_data_dir.parent / "output_multiprocess",
            'threaded': test_data_dir.parent / "output_threaded",
            'memory_optimized': test_data_dir.parent / "output_memory_optimized"
        }
        
        # 确保输出目录存在
        for dir_path in output_dirs.values():
            dir_path.mkdir(exist_ok=True)
        
        # 运行各种方法的测试
        results = {}
        
        try:
            # 测试原始方法
            results['original'] = self.test_original_method(
                test_data_dir, output_dirs['original']
            )
            
            # 测试多进程方法
            results['multiprocess'] = self.test_multiprocess_method(
                test_data_dir, output_dirs['multiprocess']
            )
            
            # 测试多线程方法
            results['threaded'] = self.test_threaded_method(
                test_data_dir, output_dirs['threaded']
            )
            
            # 测试内存优化方法
            results['memory_optimized'] = self.test_memory_optimized_method(
                test_data_dir, output_dirs['memory_optimized']
            )
            
        except Exception as e:
            print(f"测试过程中出现错误: {e}")
        
        finally:
            # 清理测试数据
            if self.test_data_dir and self.test_data_dir.exists():
                shutil.rmtree(self.test_data_dir)
            
            # 清理输出目录
            for dir_path in output_dirs.values():
                if dir_path.exists():
                    shutil.rmtree(dir_path)
        
        self.results = results
        return results
    
    def generate_report(self, results: Dict[str, any] = None) -> str:
        """
        生成性能比较报告
        
        Args:
            results: 测试结果，如果为None则使用self.results
            
        Returns:
            报告字符串
        """
        if results is None:
            results = self.results
        
        if not results:
            return "没有可用的测试结果"
        
        report = []
        report.append("=" * 60)
        report.append("HEIF转换性能比较报告")
        report.append("=" * 60)
        report.append("")
        
        # 汇总表格
        report.append("执行时间比较:")
        report.append("-" * 40)
        methods = list(results.keys())
        execution_times = [results[method]['execution_time'] for method in methods]
        
        for i, method in enumerate(methods):
            report.append(f"{method:20s}: {execution_times[i]:8.2f} 秒")
        
        # 找出最快的方法
        fastest_idx = execution_times.index(min(execution_times))
        report.append(f"\n最快方法: {methods[fastest_idx]} ({execution_times[fastest_idx]:.2f} 秒)")
        
        # 内存使用比较
        report.append("\n内存使用比较:")
        report.append("-" * 40)
        memory_usages = [results[method]['memory_used'] / 1024**2 for method in methods]  # MB
        
        for i, method in enumerate(methods):
            report.append(f"{method:20s}: {memory_usages[i]:8.1f} MB")
        
        # 性能提升分析
        baseline_time = execution_times[0]  # 假设第一个是基准方法
        report.append("\n性能提升 (相对于基准):")
        report.append("-" * 40)
        
        for i, method in enumerate(methods):
            if i == 0:
                continue
            improvement = (baseline_time - execution_times[i]) / baseline_time * 100
            report.append(f"{method:20s}: {improvement:+6.1f}%")
        
        # 详细分析每个方法
        report.append("\n\n详细分析:")
        report.append("=" * 60)
        
        for method in methods:
            report.append(f"\n{method.upper()} 方法:")
            report.append("-" * 30)
            
            result = results[method]
            report.append(f"执行时间: {result['execution_time']:.2f} 秒")
            report.append(f"内存使用: {result['memory_used'] / 1024**2:.1f} MB")
            report.append(f"峰值内存: {result['peak_memory'] / 1024**2:.1f} MB")
            
            # 如果有转换结果统计
            if 'result' in result and result['result']:
                stats = result['result']
                if isinstance(stats, dict):
                    for key, value in stats.items():
                        if isinstance(value, (int, float)):
                            report.append(f"{key}: {value}")
        
        report.append("\n" + "=" * 60)
        report.append("测试完成时间: " + time.strftime("%Y-%m-%d %H:%M:%S"))
        report.append("=" * 60)
        
        return "\n".join(report)
    
    def save_results(self, filename: str = "performance_comparison.json"):
        """保存测试结果到文件"""
        if not self.results:
            print("没有结果可以保存")
            return
        
        # 清理无法序列化的对象
        clean_results = {}
        for method, result in self.results.items():
            clean_result = {}
            for key, value in result.items():
                if key == 'profile_output':
                    continue  # 跳过性能分析输出
                elif isinstance(value, (int, float, str, list, dict, bool)):
                    clean_result[key] = value
            clean_results[method] = clean_result
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(clean_results, f, ensure_ascii=False, indent=2)
        
        print(f"结果已保存到: {filename}")

def main():
    """主函数"""
    comparator = PerformanceComparator()
    
    try:
        # 运行性能比较
        results = comparator.run_comparison(num_files=20)  # 使用较少文件进行快速测试
        
        # 生成报告
        report = comparator.generate_report(results)
        print(report)
        
        # 保存结果
        comparator.save_results()
        
        # 也保存报告文本
        with open("performance_report.txt", "w", encoding="utf-8") as f:
            f.write(report)
        
        print("\n报告已保存到: performance_report.txt")
        
    except KeyboardInterrupt:
        print("\n测试被用户中断")
    except Exception as e:
        print(f"测试过程中出现错误: {e}")

if __name__ == "__main__":
    main()