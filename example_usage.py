#!/usr/bin/env python3
"""
使用示例 - 展示如何使用各种HEIF转换工具
"""

from pathlib import Path
from optimized_converter import OptimizedHEIFConverter
from memory_optimized_converter import MemoryOptimizedConverter
import time

def example_basic_usage():
    """基本使用示例"""
    print("=== 基本使用示例 ===")
    
    # 创建转换器实例
    converter = OptimizedHEIFConverter(quality=90, max_workers=4)
    
    # 转换单个文件夹
    src_dir = Path("sample_images")
    dst_dir = Path("output_heif")
    
    if src_dir.exists():
        print(f"转换: {src_dir} -> {dst_dir}")
        stats = converter.convert_batch_multiprocess(src_dir, dst_dir)
        
        print(f"转换统计:")
        print(f"  总文件数: {stats['total_files']}")
        print(f"  成功: {stats['processed_files'] - stats['failed_files']}")
        print(f"  失败: {stats['failed_files']}")
        print(f"  总耗时: {stats['end_time'] - stats['start_time']:.2f}秒")
    else:
        print(f"源目录不存在: {src_dir}")

def example_memory_optimized():
    """内存优化使用示例"""
    print("\n=== 内存优化使用示例 ===")
    
    # 创建内存优化转换器
    converter = MemoryOptimizedConverter(
        quality=85, 
        memory_limit_gb=1.5  # 限制内存使用1.5GB
    )
    
    src_dir = Path("large_images")
    dst_dir = Path("output_heif_safe")
    
    if src_dir.exists():
        print(f"内存安全转换: {src_dir} -> {dst_dir}")
        stats = converter.convert_batch_memory_safe(
            src_dir, 
            dst_dir, 
            max_concurrent=2  # 最多2个并发
        )
        
        print(f"内存优化转换统计:")
        print(f"  总文件数: {stats['total_files']}")
        print(f"  成功: {stats['successful_files']}")
        print(f"  失败: {stats['failed_files']}")
        print(f"  内存警告: {stats.get('memory_warnings', 0)}")
    else:
        print(f"源目录不存在: {src_dir}")

def example_different_modes():
    """不同模式比较示例"""
    print("\n=== 不同模式比较示例 ===")
    
    src_dir = Path("test_images")
    dst_dir_base = Path("mode_comparison")
    
    if not src_dir.exists():
        print(f"请创建测试目录: {src_dir}")
        return
    
    # 多进程模式
    print("1. 多进程模式 (4 workers)")
    converter_mp = OptimizedHEIFConverter(quality=90, max_workers=4)
    start_time = time.time()
    stats_mp = converter_mp.convert_batch_multiprocess(
        src_dir, 
        dst_dir_base / "multiprocess"
    )
    mp_time = time.time() - start_time
    
    # 多线程模式
    print("\n2. 多线程模式 (4 threads)")
    converter_mt = OptimizedHEIFConverter(quality=90, max_workers=4)
    start_time = time.time()
    stats_mt = converter_mt.convert_batch_threaded(
        src_dir, 
        dst_dir_base / "threaded"
    )
    mt_time = time.time() - start_time
    
    # 比较结果
    print(f"\n性能比较:")
    print(f"多进程模式: {mp_time:.2f}秒")
    print(f"多线程模式: {mt_time:.2f}秒")
    print(f"性能提升: {((mt_time - mp_time) / mt_time * 100):+.1f}%")

def example_batch_folders():
    """批量文件夹转换示例"""
    print("\n=== 批量文件夹转换示例 ===")
    
    # 模拟多个文件夹
    folders = [
        "vacation_2024",
        "family_photos", 
        "work_images"
    ]
    
    converter = OptimizedHEIFConverter(quality=90, max_workers=6)
    
    for folder in folders:
        src_dir = Path(folder)
        dst_dir = Path(folder + "_HEIF")
        
        if src_dir.exists():
            print(f"转换文件夹: {src_dir}")
            stats = converter.convert_batch_multiprocess(src_dir, dst_dir)
            
            success_rate = (stats['processed_files'] - stats['failed_files']) / stats['processed_files'] * 100
            print(f"  成功率: {success_rate:.1f}%")
            print(f"  平均速度: {stats['processed_files'] / (stats['end_time'] - stats['start_time']):.1f} 文件/秒")
        else:
            print(f"  跳过不存在的文件夹: {src_dir}")

def example_custom_settings():
    """自定义设置示例"""
    print("\n=== 自定义设置示例 ===")
    
    # 高质量转换设置
    high_quality_converter = OptimizedHEIFConverter(
        quality=95,        # 高质量
        max_workers=8,     # 更多工作进程
        enable_cache=True  # 启用缓存
    )
    
    # 快速转换设置
    fast_converter = OptimizedHEIFConverter(
        quality=75,        # 较低质量但更快
        max_workers=8,     # 最大进程数
        enable_cache=False # 禁用缓存
    )
    
    print("创建了两种转换器:")
    print("1. 高质量转换器 (质量95, 8进程, 启用缓存)")
    print("2. 快速转换器 (质量75, 8进程, 禁用缓存)")
    
    # 你可以根据需要选择使用哪个转换器
    # high_quality_converter.convert_batch_multiprocess(...)
    # fast_converter.convert_batch_multiprocess(...)

def example_error_handling():
    """错误处理示例"""
    print("\n=== 错误处理示例 ===")
    
    converter = OptimizedHEIFConverter(quality=90)
    
    try:
        # 尝试转换不存在的目录
        stats = converter.convert_batch_multiprocess(
            Path("non_existent_folder"), 
            Path("output")
        )
        
        # 检查失败文件
        if stats['failed_files'] > 0:
            print(f"警告: {stats['failed_files']} 个文件转换失败")
            print("请检查日志文件获取详细信息")
        
        # 检查成功率
        if stats['total_files'] > 0:
            success_rate = (stats['processed_files'] - stats['failed_files']) / stats['total_files'] * 100
            if success_rate < 90:
                print(f"警告: 成功率较低 ({success_rate:.1f}%)")
            else:
                print(f"转换成功，成功率: {success_rate:.1f}%")
                
    except Exception as e:
        print(f"转换过程中出现错误: {e}")
        print("请检查:")
        print("1. 源目录是否存在")
        print("2. 是否有足够的磁盘空间")
        print("3. 是否有文件读写权限")

def create_sample_images():
    """创建示例图片用于测试"""
    print("\n=== 创建示例测试图片 ===")
    
    from PIL import Image
    import numpy as np
    
    # 创建测试目录
    test_dirs = ["sample_images", "test_images", "large_images"]
    
    for dir_name in test_dirs:
        test_dir = Path(dir_name)
        test_dir.mkdir(exist_ok=True)
        
        # 创建不同尺寸的测试图片
        sizes = [(1920, 1080), (2560, 1440), (3840, 2160)]
        
        for i, size in enumerate(sizes):
            width, height = size
            
            # 创建彩色渐变图片
            img_array = np.zeros((height, width, 3), dtype=np.uint8)
            
            # 创建渐变效果
            for y in range(height):
                for x in range(width):
                    r = int((x / width) * 255)
                    g = int((y / height) * 255)
                    b = int(((x + y) / (width + height)) * 255)
                    img_array[y, x] = [r, g, b]
            
            # 保存图片
            img = Image.fromarray(img_array, 'RGB')
            img.save(test_dir / f"test_{width}x{height}.jpg", 'JPEG', quality=90)
        
        print(f"在 {test_dir} 创建了 {len(sizes)} 个测试图片")

def main():
    """主函数 - 运行所有示例"""
    print("HEIF转换工具使用示例")
    print("=" * 50)
    
    # 创建示例图片
    create_sample_images()
    
    # 运行示例
    try:
        example_basic_usage()
        example_memory_optimized()
        example_different_modes()
        example_batch_folders()
        example_custom_settings()
        example_error_handling()
        
    except Exception as e:
        print(f"示例运行出错: {e}")
        print("这可能是因为缺少测试数据或权限问题")
    
    print("\n" + "=" * 50)
    print("示例运行完成!")
    print("\n提示:")
    print("1. 查看生成的测试图片了解工具效果")
    print("2. 根据实际需求选择合适的转换策略")
    print("3. 参考 README.md 获取更多详细信息")

if __name__ == "__main__":
    main()