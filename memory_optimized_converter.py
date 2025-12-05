#!/usr/bin/env python3
"""
内存优化的JPG到HEIF转换器
针对大文件和大量文件进行了特别优化
"""

from PIL import Image
from pillow_heif import register_heif_opener
from pathlib import Path
import os
import time
import gc
import psutil
import threading
from typing import List, Tuple, Dict, Any, Optional
import queue
import logging

# 注册 HEIF/HEIC 插件
register_heif_opener()

class MemoryOptimizedConverter:
    """内存优化的转换器，适合处理大量或大尺寸图片"""
    
    def __init__(self, quality: int = 90, memory_limit_gb: float = 2.0):
        """
        初始化内存优化转换器
        
        Args:
            quality: 转换质量
            memory_limit_gb: 内存使用限制（GB）
        """
        self.quality = quality
        self.memory_limit_bytes = memory_limit_gb * 1024**3
        self.logger = self._setup_logging()
        
    def _setup_logging(self) -> logging.Logger:
        """设置日志"""
        logger = logging.getLogger('MemoryOptimizedConverter')
        if not logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter(
                '%(asctime)s - %(levelname)s - %(message)s'
            )
            handler.setFormatter(formatter)
            logger.addHandler(handler)
            logger.setLevel(logging.INFO)
        return logger
    
    def _get_memory_usage(self) -> float:
        """获取当前内存使用量（字节）"""
        process = psutil.Process()
        return process.memory_info().rss
    
    def _check_memory_limit(self) -> bool:
        """检查是否超过内存限制"""
        current_memory = self._get_memory_usage()
        return current_memory < self.memory_limit_bytes
    
    def _force_gc(self):
        """强制垃圾回收"""
        gc.collect()
        # 给垃圾回收一些时间
        time.sleep(0.1)
    
    def _estimate_image_memory(self, image_path: Path) -> int:
        """估算图片加载所需的内存（字节）"""
        try:
            with Image.open(image_path) as img:
                # 估算内存使用：像素数 × 通道数 × 每通道字节数
                width, height = img.size
                channels = len(img.getbands())
                estimated_memory = width * height * channels * 4  # 4字节每像素（保守估计）
                return estimated_memory
        except:
            return 1024**3  # 默认1GB
    
    def _convert_image_safe(self, in_path: Path, out_path: Path) -> Dict[str, Any]:
        """
        安全地转换单张图片，包含内存管理
        
        Args:
            in_path: 输入路径
            out_path: 输出路径
            
        Returns:
            转换结果
        """
        result = {
            'input_path': str(in_path),
            'output_path': str(out_path),
            'success': False,
            'error': None,
            'original_size': 0,
            'converted_size': 0,
            'memory_used': 0,
            'conversion_time': 0
        }
        
        try:
            start_time = time.time()
            
            # 检查是否有足够内存
            estimated_memory = self._estimate_image_memory(in_path)
            current_memory = self._get_memory_usage()
            
            if current_memory + estimated_memory > self.memory_limit_bytes:
                self.logger.info(f"内存不足，等待垃圾回收: {in_path.name}")
                self._force_gc()
                
                # 如果仍然不足，等待其他进程完成
                if self._get_memory_usage() + estimated_memory > self.memory_limit_bytes:
                    result['error'] = "内存不足，跳过此文件"
                    return result
            
            # 记录原始文件大小
            result['original_size'] = in_path.stat().st_size
            
            # 使用上下文管理器确保资源正确释放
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
                
                # 强制释放PIL对象
                if 'im' in locals():
                    del im
            
            # 同步文件时间
            src_stat = in_path.stat()
            os.utime(out_path, times=(src_stat.st_atime, src_stat.st_mtime))
            
            # 记录结果
            result['converted_size'] = out_path.stat().st_size
            result['conversion_time'] = time.time() - start_time
            result['memory_used'] = self._get_memory_usage()
            result['success'] = True
            
            self.logger.info(f"成功: {in_path.name} "
                           f"({result['conversion_time']:.2f}s, "
                           f"内存: {result['memory_used'] / 1024**2:.1f}MB)")
            
        except Exception as e:
            result['error'] = str(e)
            self.logger.error(f"失败: {in_path.name} - {e}")
            
            # 清理可能的残留文件
            if out_path.exists():
                try:
                    out_path.unlink()
                except:
                    pass
        
        finally:
            # 确保及时垃圾回收
            gc.collect()
        
        return result
    
    def convert_batch_memory_safe(self, src_root: Path, dst_root: Path, 
                                 exts: Tuple[str, ...] = (".jpg", ".jpeg"),
                                 max_concurrent: int = 2) -> Dict[str, Any]:
        """
        内存安全的批量转换
        
        Args:
            src_root: 源目录
            dst_root: 目标目录
            exts: 文件扩展名
            max_concurrent: 最大并发数
            
        Returns:
            统计信息
        """
        self.logger.info(f"开始内存安全批量转换: {src_root} -> {dst_root}")
        self.logger.info(f"内存限制: {self.memory_limit_bytes / 1024**3:.1f}GB")
        self.logger.info(f"最大并发: {max_concurrent}")
        
        # 收集文件
        image_files = []
        for ext in exts:
            image_files.extend(src_root.rglob(f"*{ext}"))
            image_files.extend(src_root.rglob(f"*{ext.upper()}"))
        
        if not image_files:
            self.logger.warning("未找到图片文件")
            return {}
        
        # 按文件大小排序，先处理小文件
        image_files.sort(key=lambda x: x.stat().st_size)
        
        stats = {
            'total_files': len(image_files),
            'processed_files': 0,
            'successful_files': 0,
            'failed_files': 0,
            'start_time': time.time(),
            'total_size_original': 0,
            'total_size_converted': 0,
            'memory_warnings': 0
        }
        
        # 使用队列控制并发
        task_queue = queue.Queue()
        results_queue = queue.Queue()
        
        # 添加任务到队列
        for in_path in image_files:
            rel_path = in_path.relative_to(src_root)
            out_path = dst_root / rel_path.with_suffix(".heif")
            task_queue.put((in_path, out_path))
        
        def worker():
            """工作线程"""
            while True:
                try:
                    task = task_queue.get_nowait()
                except queue.Empty:
                    break
                
                in_path, out_path = task
                result = self._convert_image_safe(in_path, out_path)
                results_queue.put(result)
                task_queue.task_done()
        
        # 启动工作线程
        threads = []
        for _ in range(max_concurrent):
            thread = threading.Thread(target=worker)
            thread.start()
            threads.append(thread)
        
        # 监控进度和内存
        completed_files = 0
        while completed_files < len(image_files):
            try:
                result = results_queue.get(timeout=1.0)
                
                # 更新统计
                completed_files += 1
                stats['processed_files'] += 1
                
                if result['success']:
                    stats['successful_files'] += 1
                    stats['total_size_original'] += result.get('original_size', 0)
                    stats['total_size_converted'] += result.get('converted_size', 0)
                else:
                    stats['failed_files'] += 1
                    if "内存不足" in result.get('error', ''):
                        stats['memory_warnings'] += 1
                
                # 显示进度
                progress = (completed_files / len(image_files)) * 100
                elapsed = time.time() - stats['start_time']
                speed = completed_files / elapsed if elapsed > 0 else 0
                current_memory = self._get_memory_usage()
                
                print(f"\r进度: {progress:.1f}% ({completed_files}/{len(image_files)}) "
                      f"速度: {speed:.1f} 文件/秒 "
                      f"内存: {current_memory / 1024**2:.1f}MB "
                      f"失败: {stats['failed_files']}", end='', flush=True)
                
                # 内存警告
                if current_memory > self.memory_limit_bytes * 0.9:
                    self.logger.warning(f"内存使用接近限制: {current_memory / 1024**3:.1f}GB")
                
            except queue.Empty:
                continue
        
        # 等待所有线程完成
        for thread in threads:
            thread.join()
        
        # 最终统计
        total_time = time.time() - stats['start_time']
        compression_ratio = 0
        if stats['total_size_original'] > 0:
            compression_ratio = ((stats['total_size_original'] - stats['total_size_converted']) / 
                               stats['total_size_original'] * 100)
        
        print(f"\n=== 内存安全转换完成 ===")
        print(f"总文件数: {stats['total_files']}")
        print(f"成功: {stats['successful_files']}")
        print(f"失败: {stats['failed_files']}")
        print(f"总耗时: {total_time:.2f}秒")
        print(f"平均速度: {stats['processed_files'] / total_time:.1f} 文件/秒")
        print(f"压缩率: {compression_ratio:.1f}%")
        if stats['memory_warnings'] > 0:
            print(f"内存警告次数: {stats['memory_warnings']}")
        
        return stats

def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='内存优化的HEIF转换工具')
    parser.add_argument('src', help='源目录')
    parser.add_argument('dst', help='目标目录')
    parser.add_argument('-q', '--quality', type=int, default=90,
                       help='转换质量 (1-100, 默认: 90)')
    parser.add_argument('-m', '--memory-limit', type=float, default=2.0,
                       help='内存限制 (GB, 默认: 2.0)')
    parser.add_argument('-c', '--concurrent', type=int, default=2,
                       help='最大并发数 (默认: 2)')
    parser.add_argument('--exts', nargs='+', default=['.jpg', '.jpeg'],
                       help='要转换的文件扩展名')
    
    args = parser.parse_args()
    
    # 创建转换器
    converter = MemoryOptimizedConverter(
        quality=args.quality,
        memory_limit_gb=args.memory_limit
    )
    
    # 执行转换
    stats = converter.convert_batch_memory_safe(
        Path(args.src),
        Path(args.dst),
        tuple(args.exts),
        max_concurrent=args.concurrent
    )

if __name__ == "__main__":
    main()