import os
import shutil
import logging
import subprocess
from typing import Dict, Any, Tuple
import psutil
from django.conf import settings

logger = logging.getLogger('tubepilot.resource_guard')

class HardwareResourceGuard:
    """
    Monitors hardware metrics on Windows 11 (16GB RAM, RTX 4050 6GB VRAM, 256GB SSD)
    and acts as an admission controller preventing system memory exhaustion or GPU thrashing.
    Provides graceful fallback when NVIDIA utilities or GPU monitoring are unavailable.
    """

    @classmethod
    def get_hardware_metrics(cls) -> Dict[str, Any]:
        """
        Gathers live CPU, RAM, Disk, and GPU/VRAM statistics.
        """
        # 1. CPU
        cpu_percent = psutil.cpu_percent(interval=0.1)

        # 2. RAM
        vm = psutil.virtual_memory()
        total_ram_gb = round(vm.total / (1024 ** 3), 2)
        avail_ram_gb = round(vm.available / (1024 ** 3), 2)
        ram_percent = vm.percent

        # 3. Disk
        media_root = str(settings.MEDIA_ROOT)
        drive_path = os.path.splitdrive(os.path.abspath(media_root))[0] + '\\'
        try:
            total_disk, used_disk, free_disk = shutil.disk_usage(drive_path)
            total_disk_gb = round(total_disk / (1024 ** 3), 2)
            free_disk_gb = round(free_disk / (1024 ** 3), 2)
            disk_percent = round((used_disk / total_disk) * 100, 1)
        except Exception:
            total_disk_gb, free_disk_gb, disk_percent = 0.0, 0.0, 0.0

        # 4. GPU / VRAM via nvidia-smi with graceful fallback
        gpu_info = cls._get_nvidia_gpu_metrics()

        return {
            'cpu': {
                'utilization_percent': cpu_percent,
                'core_count': psutil.cpu_count(logical=True),
                'physical_cores': psutil.cpu_count(logical=False),
            },
            'ram': {
                'total_gb': total_ram_gb,
                'available_gb': avail_ram_gb,
                'used_percent': ram_percent,
                'is_low_memory': avail_ram_gb < 1.5 or ram_percent > 90.0,
            },
            'disk': {
                'drive': drive_path,
                'total_gb': total_disk_gb,
                'free_gb': free_disk_gb,
                'used_percent': disk_percent,
                'is_low_disk': free_disk_gb < 3.0,
            },
            'gpu': gpu_info,
            'target_profile': 'Windows 11 / 16GB RAM / RTX 4050 6GB VRAM'
        }

    @classmethod
    def _get_nvidia_gpu_metrics(cls) -> Dict[str, Any]:
        try:
            cmd = [
                'nvidia-smi',
                '--query-gpu=name,memory.total,memory.used,memory.free,utilization.gpu,temperature.gpu',
                '--format=csv,noheader,nounits'
            ]
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=2.0)
            if res.returncode == 0 and res.stdout.strip():
                parts = [p.strip() for p in res.stdout.strip().split(',')]
                if len(parts) >= 6:
                    return {
                        'available': True,
                        'name': parts[0],
                        'vram_total_mb': float(parts[1]),
                        'vram_used_mb': float(parts[2]),
                        'vram_free_mb': float(parts[3]),
                        'gpu_util_percent': float(parts[4]),
                        'temperature_c': float(parts[5]),
                    }
        except Exception as e:
            logger.debug("NVIDIA GPU query skipped or unavailable: %s", e)

        return {
            'available': False,
            'name': 'NVIDIA GPU (Offline / Query Unavailable)',
            'vram_total_mb': 0.0,
            'vram_used_mb': 0.0,
            'vram_free_mb': 0.0,
            'gpu_util_percent': 0.0,
            'temperature_c': 0.0,
        }

    @classmethod
    def can_dispatch_job(cls, job_type: str) -> Tuple[bool, str]:
        """
        Admission control check before initiating intensive workloads.
        Returns (is_permitted, reason).
        """
        metrics = cls.get_hardware_metrics()

        # Check Disk
        if metrics['disk']['is_low_disk']:
            return False, f"Disk space critically low ({metrics['disk']['free_gb']} GB free). Minimum 3.0 GB required."

        if job_type in ['VIDEO_RENDER', 'FFMPEG_ASSEMBLY']:
            if metrics['ram']['available_gb'] < 1.5:
                return False, f"Insufficient available RAM ({metrics['ram']['available_gb']} GB available). Minimum 1.5 GB required for FFmpeg rendering."
            if metrics['ram']['used_percent'] > 92.0:
                return False, f"RAM usage too high ({metrics['ram']['used_percent']}%). Postponing video rendering to prevent paging."

        elif job_type in ['AI_INFERENCE', 'MODEL_LOAD']:
            if metrics['ram']['available_gb'] < 1.0:
                return False, f"Insufficient available RAM ({metrics['ram']['available_gb']} GB available). Minimum 1.0 GB required for local LLM."

        return True, "SYSTEM_RESOURCES_ADEQUATE"

