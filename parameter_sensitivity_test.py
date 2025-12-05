#!/usr/bin/env python3
"""
参数敏感性测试 - 分析不同参数设置对性能的影响
"""

import time
import psutil
import os
from pathlib import Path
import tempfile
import shutil
import json
from typing import Dict, List, Tuple, Any
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image
import itertools

# 导入转换器
from optimized_converter import OptimizedHEIFConverter
from memory_optimized_converter import MemoryOptimizedConverter

class ParameterSensitivityTester:
    """参数敏感性测试器"""
    
    def __init__(self):
        self.test_data_dir = None
        self.results = {}
        
    def create_test_data(self, num_files: int = 20, 
                        sizes: List[Tuple[int, int]] = None) -> Path:
        """创建测试数据"""
        if sizes is None:
            sizes = [(1920, 1080), (2560, 1440)]  # 中等大小图片
        
        self.test_data_dir = Path(tempfile.mkdtemp(prefix="param_test_"))
        
        for i in range(num_files):
            width, height = sizes[i % len(sizes)]
            
            # 创建测试图片
            img_array = np.random.randint(0, 255, (height, width, 3), dtype=np.uint8)
            img = Image.fromarray(img_array, 'RGB')
            
            img_path = self.test_data_dir / f"test_{i:03d}.jpg"
            img.save(img_path, 'JPEG', quality=90)
        
        return self.test_data_dir
    
    def test_quality_impact(self, src_dir: Path, dst_base: Path) -> Dict[str, Any]:
        """测试质量参数对性能的影响"""
        print("测试质量参数影响...")
        
        qualities = [50, 70, 85, 95]
        results = {}
        
        for quality in qualities:
            print(f"  测试质量 {quality}...")
            
            dst_dir = dst_base / f"quality_{quality}"
            converter = OptimizedHEIFConverter(quality=quality, max_workers=4)
            
            start_time = time.time()
            start_memory = psutil.Process().memory_info().rss
            
            stats = converter.convert_batch_multiprocess(src_dir, dst_dir)
            
            end_time = time.time()
            end_memory = psutil.Process().memory_info().rss
            
            results[f"quality_{quality}"] = {
                'quality': quality,
                'execution_time': end_time - start_time,
                'memory_used': end_memory - start_memory,
                'stats': stats,
                'avg_file_size': self._calculate_avg_file_size(dst_dir)
            }
        
        return results
    
    def test_workers_impact(self, src_dir: Path, dst_base: Path) -> Dict[str, Any]:
        """测试工作进程数对性能的影响"""
        print("测试工作进程数影响...")
        
        workers_list = [1, 2, 4, 6, 8]
        results = {}
        
        for workers in workers_list:
            print(f"  测试 {workers} 个工作进程...")
            
            dst_dir = dst_base / f"workers_{workers}"
            converter = OptimizedHEIFConverter(quality=90, max_workers=workers)
            
            start_time = time.time()
            start_memory = psutil.Process().memory_info().rss
            start_cpu = psutil.cpu_percent(interval=None)
            
            stats = converter.convert_batch_multiprocess(src_dir, dst_dir)
            
            end_time = time.time()
            end_memory = psutil.Process().memory_info().rss
            end_cpu = psutil.cpu_percent(interval=None)
            
            results[f"workers_{workers}"] = {
                'workers': workers,
                'execution_time': end_time - start_time,
                'memory_used': end_memory - start_memory,
                'cpu_usage': max(start_cpu, end_cpu),
                'stats': stats,
                'efficiency': stats['total_files'] / (end_time - start_time) if end_time > start_time else 0
            }
        
        return results
    
    def test_memory_limit_impact(self, src_dir: Path, dst_base: Path) -> Dict[str, Any]:
        """测试内存限制对性能的影响"""
        print("测试内存限制影响...")
        
        memory_limits = [0.5, 1.0, 2.0, 4.0]  # GB
        results = {}
        
        for memory_limit in memory_limits:
            print(f"  测试内存限制 {memory_limit}GB...")
            
            dst_dir = dst_base / f"memory_{memory_limit}GB"
            converter = MemoryOptimizedConverter(
                quality=90, 
                memory_limit_gb=memory_limit
            )
            
            start_time = time.time()
            start_memory = psutil.Process().memory_info().rss
            
            stats = converter.convert_batch_memory_safe(
                src_dir, dst_dir, max_concurrent=2
            )
            
            end_time = time.time()
            end_memory = psutil.Process().memory_info().rss
            
            results[f"memory_{memory_limit}GB"] = {
                'memory_limit': memory_limit,
                'execution_time': end_time - start_time,
                'memory_used': end_memory - start_memory,
                'peak_memory': max(start_memory, end_memory),
                'stats': stats,
                'memory_warnings': stats.get('memory_warnings', 0)
            }
        
        return results
    
    def test_concurrent_impact(self, src_dir: Path, dst_base: Path) -> Dict[str, Any]:
        """测试并发数对内存优化模式的影响"""
        print("测试并发数影响...")
        
        concurrent_list = [1, 2, 3, 4]
        results = {}
        
        for concurrent in concurrent_list:
            print(f"  测试并发数 {concurrent}...")
            
            dst_dir = dst_base / f"concurrent_{concurrent}"
            converter = MemoryOptimizedConverter(
                quality=90, 
                memory_limit_gb=2.0
            )
            
            start_time = time.time()
            start_memory = psutil.Process().memory_info().rss
            
            stats = converter.convert_batch_memory_safe(
                src_dir, dst_dir, max_concurrent=concurrent
            )
            
            end_time = time.time()
            end_memory = psutil.Process().memory_info().rss
            
            results[f"concurrent_{concurrent}"] = {
                'concurrent': concurrent,
                'execution_time': end_time - start_time,
                'memory_used': end_memory - start_memory,
                'stats': stats,
                'memory_warnings': stats.get('memory_warnings', 0)
            }
        
        return results
    
    def test_file_size_impact(self, base_src_dir: Path, dst_base: Path) -> Dict[str, Any]:
        """测试不同文件大小对性能的影响"""
        print("测试文件大小影响...")
        
        # 创建不同大小的测试图片
        sizes = [
            (800, 600),      # 小图片
            (1920, 1080),    # 中等图片
            (3840, 2160),    # 大图片
            (5120, 2880)     # 超大图片
        ]
        
        results = {}
        
        for width, height in sizes:
            size_name = f"{width}x{height}"
            print(f"  测试 {size_name} 图片...")
            
            # 创建特定大小的测试目录
            src_dir = base_src_dir / size_name
            src_dir.mkdir(exist_ok=True)
            
            # 创建测试图片
            for i in range(5):  # 每个尺寸5个文件
                img_array = np.random.randint(0, 255, (height, width, 3), dtype=np.uint8)
                img = Image.fromarray(img_array, 'RGB')
                img.save(src_dir / f"test_{i}.jpg", 'JPEG', quality=90)
            
            dst_dir = dst_base / f"size_{size_name}"
            converter = OptimizedHEIFConverter(quality=90, max_workers=4)
            
            start_time = time.time()
            stats = converter.convert_batch_multiprocess(src_dir, dst_dir)
            end_time = time.time()
            
            results[f"size_{size_name}"] = {
                'resolution': size_name,
                'pixels': width * height,
                'execution_time': end_time - start_time,
                'time_per_file': (end_time - start_time) / 5,
                'stats': stats
            }
        
        return results
    
    def _calculate_avg_file_size(self, directory: Path) -> float:
        """计算目录中文件的平均大小"""
        if not directory.exists():
            return 0
        
        files = list(directory.rglob("*.heif"))
        if not files:
            return 0
        
        total_size = sum(f.stat().st_size for f in files)
        return total_size / len(files)
    
    def run_all_tests(self, num_files: int = 15) -> Dict[str, Any]:
        """运行所有参数敏感性测试"""
        print("开始参数敏感性测试...")
        print(f"测试文件数: {num_files}")
        
        # 创建测试数据
        test_data_dir = self.create_test_data(num_files)
        output_base = test_data_dir.parent / "param_test_output"
        output_base.mkdir(exist_ok=True)
        
        all_results = {}
        
        try:
            # 运行各项测试
            print("\n1. 测试质量参数影响")
            all_results['quality'] = self.test_quality_impact(
                test_data_dir, output_base / "quality"
            )
            
            print("\n2. 测试工作进程数影响")
            all_results['workers'] = self.test_workers_impact(
                test_data_dir, output_base / "workers"
            )
            
            print("\n3. 测试内存限制影响")
            all_results['memory'] = self.test_memory_limit_impact(
                test_data_dir, output_base / "memory"
            )
            
            print("\n4. 测试并发数影响")
            all_results['concurrent'] = self.test_concurrent_impact(
                test_data_dir, output_base / "concurrent"
            )
            
            print("\n5. 测试文件大小影响")
            all_results['file_size'] = self.test_file_size_impact(
                test_data_dir, output_base / "file_size"
            )
            
        finally:
            # 清理测试数据
            if test_data_dir.exists():
                shutil.rmtree(test_data_dir)
            if output_base.exists():
                shutil.rmtree(output_base)
        
        self.results = all_results
        return all_results
    
    def generate_parameter_report(self, results: Dict[str, Any] = None) -> str:
        """生成参数敏感性分析报告"""
        if results is None:
            results = self.results
        
        if not results:
            return "没有测试结果可以分析"
        
        report = []
        report.append("=" * 70)
        report.append("参数敏感性分析报告")
        report.append("=" * 70)
        report.append("")
        
        # 质量参数分析
        if 'quality' in results:
            report.append("1. 质量参数影响分析:")
            report.append("-" * 40)
            quality_data = results['quality']
            
            qualities = []
            times = []
            sizes = []
            
            for key, data in quality_data.items():
                qualities.append(data['quality'])
                times.append(data['execution_time'])
                sizes.append(data['avg_file_size'] / 1024)  # KB
            
            # 找出最佳质量设置
            best_quality_idx = times.index(min(times))
            report.append(f"最快转换质量: {qualities[best_quality_idx]} (耗时 {min(times):.2f}秒)")
            report.append(f"文件大小范围: {min(sizes):.1f}KB - {max(sizes):.1f}KB")
            report.append("")
        
        # 工作进程数分析
        if 'workers' in results:
            report.append("2. 工作进程数影响分析:")
            report.append("-" * 40)
            workers_data = results['workers']
            
            workers = []
            times = []
            efficiencies = []
            
            for key, data in workers_data.items():
                workers.append(data['workers'])
                times.append(data['execution_time'])
                efficiencies.append(data['efficiency'])
            
            # 找出最佳工作进程数
            best_workers_idx = times.index(min(times))
            report.append(f"最佳工作进程数: {workers[best_workers_idx]} (耗时 {min(times):.2f}秒)")
            report.append(f"最高效率: {max(efficiencies):.1f} 文件/秒")
            
            # 分析扩展性
            baseline_time = times[0]  # 1个worker的时间
            for i, worker_count in enumerate(workers):
                if worker_count > 1:
                    speedup = baseline_time / times[i]
                    efficiency = speedup / worker_count * 100
                    report.append(f"  {worker_count}进程: 加速 {speedup:.2f}x, 效率 {efficiency:.1f}%")
            report.append("")
        
        # 内存限制分析
        if 'memory' in results:
            report.append("3. 内存限制影响分析:")
            report.append("-" * 40)
            memory_data = results['memory']
            
            limits = []
            times = []
            warnings = []
            
            for key, data in memory_data.items():
                limits.append(data['memory_limit'])
                times.append(data['execution_time'])
                warnings.append(data['memory_warnings'])
            
            # 找出最佳内存设置
            best_memory_idx = times.index(min(times))
            report.append(f"最佳内存限制: {limits[best_memory_idx]}GB (耗时 {min(times):.2f}秒)")
            report.append(f"内存警告次数: {sum(warnings)}")
            report.append("")
        
        # 文件大小影响分析
        if 'file_size' in results:
            report.append("4. 文件大小影响分析:")
            report.append("-" * 40)
            size_data = results['file_size']
            
            resolutions = []
            times_per_file = []
            pixel_counts = []
            
            for key, data in size_data.items():
                resolutions.append(data['resolution'])
                times_per_file.append(data['time_per_file'])
                pixel_counts.append(data['pixels'])
            
            # 分析处理速度趋势
            report.append("分辨率 -> 单文件处理时间:")
            for i, resolution in enumerate(resolutions):
                report.append(f"  {resolution}: {times_per_file[i]:.3f}秒/文件")
            
            # 计算复杂度分析
            if len(pixel_counts) > 1:
                # 假设处理时间与像素数的关系: time = k * pixels^n
                # 使用对数回归估算n
                log_pixels = np.log(pixel_counts)
                log_times = np.log(times_per_file)
                
                # 简单线性拟合
                n = np.polyfit(log_pixels, log_times, 1)[0]
                report.append(f"处理复杂度: O(pixels^{n:.2f})")
            report.append("")
        
        # 参数推荐
        report.append("5. 参数推荐:")
        report.append("-" * 40)
        report.append("基于测试结果的建议:")
        
        if 'quality' in results and 'workers' in results:
            best_quality = qualities[best_quality_idx]
            best_workers = workers[times.index(min(times))]
            
            report.append(f"• 推荐质量设置: {best_quality} (平衡速度和质量)")
            report.append(f"• 推荐工作进程数: {best_workers} (基于您的硬件)")
            
            if 'memory' in results:
                best_memory = limits[times.index(min(times))]
                report.append(f"• 推荐内存限制: {best_memory}GB")
        
        report.append("• 对于小文件(<2MB): 可增加工作进程数到CPU核心数")
        report.append("• 对于大文件(>10MB): 建议减少工作进程数，使用内存优化模式")
        report.append("• 质量设置85-90通常是最佳选择")
        
        return "\n".join(report)
    
    def save_results(self, filename: str = "parameter_sensitivity_results.json"):
        """保存测试结果"""
        if not self.results:
            print("没有结果可以保存")
            return
        
        # 清理无法序列化的对象
        clean_results = {}
        for test_name, test_data in self.results.items():
            clean_results[test_name] = {}
            for case_name, case_data in test_data.items():
                clean_case_data = {}
                for key, value in case_data.items():
                    if isinstance(value, (int, float, str, list, dict, bool)):
                        clean_case_data[key] = value
                clean_results[test_name][case_name] = clean_case_data
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(clean_results, f, ensure_ascii=False, indent=2)
        
        print(f"结果已保存到: {filename}")

def main():
    """主函数"""
    tester = ParameterSensitivityTester()
    
    try:
        # 运行参数敏感性测试
        results = tester.run_all_tests(num_files=10)  # 使用较少文件快速测试
        
        # 生成分析报告
        report = tester.generate_parameter_report(results)
        print(report)
        
        # 保存结果
        tester.save_results()
        
        # 保存报告
        with open("parameter_sensitivity_report.txt", "w", encoding="utf-8") as f:
            f.write(report)
        
        print(f"\n详细报告已保存到: parameter_sensitivity_report.txt")
        
    except Exception as e:
        print(f"测试过程中出现错误: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()