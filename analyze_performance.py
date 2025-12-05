#!/usr/bin/env python3
"""
性能分析脚本 - 分析JPG到HEIF转换的性能瓶颈
"""

import time
import psutil
import os
from pathlib import Path
from PIL import Image
from pillow_heif import register_heif_opener
import cProfile
import pstats

# 注册 HEIF/HEIC 插件
register_heif_opener()

def analyze_current_performance():
    """分析当前代码的性能特征"""
    
    print("=== 性能分析报告 ===")
    print(f"CPU核心数: {psutil.cpu_count()}")
    print(f"内存总量: {psutil.virtual_memory().total / (1024**3):.2f} GB")
    print(f"可用内存: {psutil.virtual_memory().available / (1024**3):.2f} GB")
    
    # 测试图片加载和转换的时间
    test_image_path = None
    for ext in ['.jpg', '.jpeg', '.JPG', '.JPEG']:
        test_files = list(Path('.').rglob(f"*{ext}"))
        if test_files:
            test_image_path = test_files[0]
            break
    
    if test_image_path:
        print(f"\n测试图片: {test_image_path}")
        
        # 测试图片加载时间
        start_time = time.time()
        with Image.open(test_image_path) as im:
            load_time = time.time() - start_time
            print(f"图片加载时间: {load_time:.3f}秒")
            print(f"图片尺寸: {im.size}")
            print(f"图片模式: {im.mode}")
            
            # 测试转换时间
            start_time = time.time()
            if im.mode in ("RGBA", "LA", "P"):
                im = im.convert("RGB")
            
            # 测试HEIF保存时间
            temp_output = Path("temp_test.heif")
            im.save(temp_output, format="HEIF", quality=90)
            convert_time = time.time() - start_time
            print(f"HEIF转换时间: {convert_time:.3f}秒")
            
            # 清理测试文件
            if temp_output.exists():
                temp_output.unlink()
    
    # 分析I/O性能
    disk_io = psutil.disk_io_counters()
    if disk_io:
        print(f"\n磁盘I/O统计:")
        print(f"读取速度: {disk_io.read_bytes / (1024**2):.2f} MB")
        print(f"写入速度: {disk_io.write_bytes / (1024**2):.2f} MB")
    
    return True

if __name__ == "__main__":
    analyze_current_performance()