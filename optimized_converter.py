#!/usr/bin/env python3
"""
优化的JPG到HEIF批量转换器
包含多种性能优化策略：多进程、内存优化、进度跟踪等
"""

from PIL import Image
from pillow_heif import register_heif_opener
from pathlib import Path
import os
import time
import multiprocessing
from multiprocessing import Pool, cpu_count
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading
import queue
import logging
from typing import List, Tuple, Dict, Any
import json
import hashlib
from datetime import datetime

# 注册 HEIF/HEIC 插件
register_heif_opener()

class OptimizedHEIFConverter:
    """优化的HEIF转换器类"""
    
    def __init__(self, quality: int = 90, max_workers: int = None, enable_cache: bool = True):
        """
        初始化转换器
        
        Args:
            quality: 编码质量 (1-100)
            max_workers: 最大工作进程数，None表示使用CPU核心数
            enable_cache: 是否启用转换缓存
        """
        self.quality = quality
        self.max_workers = max_workers or min(cpu_count(), 8)  # 限制最大8进程避免内存溢出
        self.enable_cache = enable_cache
        self.conversion_cache = {}
        self.stats = {
            'total_files': 0,
            'processed_files': 0,
            'failed_files': 0,
            'start_time': None,
            'end_time': None,
            'total_size_original': 0,
            'total_size_converted': 0
        }
        
        # 设置日志
        self._setup_logging()
    
    def _setup_logging(self):
        """设置日志系统"""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler('heif_conversion.log'),
                logging.StreamHandler()
            ]
        )
        self.logger = logging.getLogger(__name__)
    
    def _get_file_hash(self, file_path: Path) -> str:
        """计算文件哈希值用于缓存"""
        hasher = hashlib.md5()
        try:
            with open(file_path, 'rb') as f:
                for chunk in iter(lambda: f.read(4096), b""):
                    hasher.update(chunk)
            return hasher.hexdigest()
        except:
            return ""
    
    def _convert_single_image(self, args: Tuple[Path, Path]) -> Dict[str, Any]:
        """
        转换单张图片（用于多进程）
        
        Args:
            args: (输入路径, 输出路径) 元组
            
        Returns:
            转换结果字典
        """
        in_path, out_path = args
        result = {
            'input_path': str(in_path),
            'output_path': str(out_path),
            'success': False,
            'error': None,
            'original_size': 0,
            'converted_size': 0,
            'conversion_time': 0
        }
        
        try:
            start_time = time.time()
            
            # 检查缓存
            if self.enable_cache:
                file_hash = self._get_file_hash(in_path)
                if file_hash in self.conversion_cache:
                    self.logger.info(f"使用缓存: {in_path}")
                    return self.conversion_cache[file_hash]
            
            # 读取原始文件大小
            result['original_size'] = in_path.stat().st_size
            
            # 打开并转换图片
            with Image.open(in_path) as im:
                # 处理颜色模式
                if im.mode in ("RGBA", "LA", "P"):
                    im = im.convert("RGB")
                
                # 获取EXIF数据
                exif_bytes = im.info.get("exif")
                
                # 创建输出目录
                out_path.parent.mkdir(parents=True, exist_ok=True)
                
                # 保存为HEIF格式
                save_kwargs = {
                    'format': "HEIF",
                    'quality': self.quality
                }
                if exif_bytes:
                    save_kwargs['exif'] = exif_bytes
                
                im.save(out_path, **save_kwargs)
            
            # 同步文件时间
            src_stat = in_path.stat()
            os.utime(out_path, times=(src_stat.st_atime, src_stat.st_mtime))
            
            # 记录转换后文件大小
            result['converted_size'] = out_path.stat().st_size
            result['conversion_time'] = time.time() - start_time
            result['success'] = True
            
            # 更新缓存
            if self.enable_cache:
                file_hash = self._get_file_hash(in_path)
                self.conversion_cache[file_hash] = result.copy()
            
            self.logger.info(f"成功: {in_path.name} ({result['conversion_time']:.2f}s)")
            
        except Exception as e:
            result['error'] = str(e)
            self.logger.error(f"失败: {in_path.name} - {e}")
        
        return result
    
    def _update_progress(self, result: Dict[str, Any]):
        """更新进度统计"""
        with threading.Lock():
            self.stats['processed_files'] += 1
            if result['success']:
                self.stats['total_size_original'] += result.get('original_size', 0)
                self.stats['total_size_converted'] += result.get('converted_size', 0)
            else:
                self.stats['failed_files'] += 1
            
            # 显示进度
            progress = (self.stats['processed_files'] / self.stats['total_files']) * 100
            elapsed = time.time() - self.stats['start_time']
            speed = self.stats['processed_files'] / elapsed if elapsed > 0 else 0
            
            print(f"\r进度: {progress:.1f}% ({self.stats['processed_files']}/{self.stats['total_files']}) "
                  f"速度: {speed:.1f} 文件/秒 "
                  f"失败: {self.stats['failed_files']}", end='', flush=True)
    
    def convert_batch_multiprocess(self, src_root: Path, dst_root: Path, 
                                 exts: Tuple[str, ...] = (".jpg", ".jpeg")) -> Dict[str, Any]:
        """
        使用多进程批量转换图片
        
        Args:
            src_root: 源目录
            dst_root: 目标目录
            exts: 要处理的文件扩展名
            
        Returns:
            转换统计信息
        """
        self.logger.info(f"开始批量转换: {src_root} -> {dst_root}")
        self.logger.info(f"使用 {self.max_workers} 个工作进程")
        
        # 收集所有需要转换的文件
        image_files = []
        for ext in exts:
            image_files.extend(src_root.rglob(f"*{ext}"))
            image_files.extend(src_root.rglob(f"*{ext.upper()}"))
        
        if not image_files:
            self.logger.warning("未找到需要转换的图片文件")
            return self.stats
        
        # 初始化统计
        self.stats = {
            'total_files': len(image_files),
            'processed_files': 0,
            'failed_files': 0,
            'start_time': time.time(),
            'end_time': None,
            'total_size_original': 0,
            'total_size_converted': 0
        }
        
        # 准备转换任务
        conversion_tasks = []
        for in_path in image_files:
            rel_path = in_path.relative_to(src_root)
            out_path = dst_root / rel_path.with_suffix(".heif")
            conversion_tasks.append((in_path, out_path))
        
        self.logger.info(f"找到 {len(conversion_tasks)} 个文件需要转换")
        
        # 使用多进程池进行转换
        with Pool(processes=self.max_workers) as pool:
            # 使用imap_unordered获得更好的性能
            results = pool.imap_unordered(
                self._convert_single_image, 
                conversion_tasks,
                chunksize=max(1, len(conversion_tasks) // (self.max_workers * 4))
            )
            
            # 处理结果
            for result in results:
                self._update_progress(result)
        
        self.stats['end_time'] = time.time()
        self._print_final_stats()
        
        return self.stats
    
    def convert_batch_threaded(self, src_root: Path, dst_root: Path, 
                              exts: Tuple[str, ...] = (".jpg", ".jpeg")) -> Dict[str, Any]:
        """
        使用多线程批量转换图片（适合I/O密集型任务）
        
        Args:
            src_root: 源目录
            dst_root: 目标目录
            exts: 要处理的文件扩展名
            
        Returns:
            转换统计信息
        """
        self.logger.info(f"开始多线程批量转换: {src_root} -> {dst_root}")
        
        # 收集所有需要转换的文件
        image_files = []
        for ext in exts:
            image_files.extend(src_root.rglob(f"*{ext}"))
            image_files.extend(src_root.rglob(f"*{ext.upper()}"))
        
        if not image_files:
            self.logger.warning("未找到需要转换的图片文件")
            return self.stats
        
        # 初始化统计
        self.stats = {
            'total_files': len(image_files),
            'processed_files': 0,
            'failed_files': 0,
            'start_time': time.time(),
            'end_time': None,
            'total_size_original': 0,
            'total_size_converted': 0
        }
        
        # 准备转换任务
        conversion_tasks = []
        for in_path in image_files:
            rel_path = in_path.relative_to(src_root)
            out_path = dst_root / rel_path.with_suffix(".heif")
            conversion_tasks.append((in_path, out_path))
        
        # 使用线程池进行转换
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            # 提交所有任务
            future_to_task = {
                executor.submit(self._convert_single_image, task): task 
                for task in conversion_tasks
            }
            
            # 处理完成的任务
            for future in as_completed(future_to_task):
                result = future.result()
                self._update_progress(result)
        
        self.stats['end_time'] = time.time()
        self._print_final_stats()
        
        return self.stats
    
    def _print_final_stats(self):
        """打印最终统计信息"""
        total_time = self.stats['end_time'] - self.stats['start_time']
        success_rate = ((self.stats['processed_files'] - self.stats['failed_files']) / 
                       self.stats['processed_files'] * 100) if self.stats['processed_files'] > 0 else 0
        
        compression_ratio = 0
        if self.stats['total_size_original'] > 0:
            compression_ratio = ((self.stats['total_size_original'] - self.stats['total_size_converted']) / 
                               self.stats['total_size_original'] * 100)
        
        print(f"\n=== 转换完成 ===")
        print(f"总文件数: {self.stats['total_files']}")
        print(f"成功: {self.stats['processed_files'] - self.stats['failed_files']}")
        print(f"失败: {self.stats['failed_files']}")
        print(f"成功率: {success_rate:.1f}%")
        print(f"总耗时: {total_time:.2f}秒")
        print(f"平均速度: {self.stats['processed_files'] / total_time:.1f} 文件/秒")
        print(f"原始总大小: {self.stats['total_size_original'] / (1024**2):.1f} MB")
        print(f"转换后总大小: {self.stats['total_size_converted'] / (1024**2):.1f} MB")
        print(f"压缩率: {compression_ratio:.1f}%")
        
        self.logger.info(f"转换完成 - 成功率: {success_rate:.1f}%, 耗时: {total_time:.2f}s")

def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='优化的HEIF批量转换工具')
    parser.add_argument('src', help='源目录')
    parser.add_argument('dst', help='目标目录')
    parser.add_argument('-q', '--quality', type=int, default=90, 
                       help='转换质量 (1-100, 默认: 90)')
    parser.add_argument('-w', '--workers', type=int, default=None,
                       help='工作进程数 (默认: CPU核心数)')
    parser.add_argument('-t', '--threads', action='store_true',
                       help='使用多线程而非多进程')
    parser.add_argument('--no-cache', action='store_true',
                       help='禁用转换缓存')
    parser.add_argument('--exts', nargs='+', default=['.jpg', '.jpeg'],
                       help='要转换的文件扩展名')
    
    args = parser.parse_args()
    
    # 创建转换器
    converter = OptimizedHEIFConverter(
        quality=args.quality,
        max_workers=args.workers,
        enable_cache=not args.no_cache
    )
    
    # 执行转换
    if args.threads:
        stats = converter.convert_batch_threaded(
            Path(args.src), 
            Path(args.dst), 
            tuple(args.exts)
        )
    else:
        stats = converter.convert_batch_multiprocess(
            Path(args.src), 
            Path(args.dst), 
            tuple(args.exts)
        )

if __name__ == "__main__":
    main()