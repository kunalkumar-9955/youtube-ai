import socket
import shutil
import subprocess
import os

print("Python:", shutil.which("python"))
print("Node:", shutil.which("node"))
print("FFmpeg:", shutil.which("ffmpeg"))
print("PSQL:", shutil.which("psql") or (r"C:\Program Files\PostgreSQL\18\bin\psql.exe" if os.path.exists(r"C:\Program Files\PostgreSQL\18\bin\psql.exe") else None))

def check_port(host, port):
    s = socket.socket()
    s.settimeout(2.0)
    try:
        res = s.connect_ex((host, port))
        return res == 0
    except Exception:
        return False
    finally:
        s.close()

print("Port 5432 (PostgreSQL):", check_port("127.0.0.1", 5432))
print("Port 6379 (Redis):", check_port("127.0.0.1", 6379))
print("Port 11434 (Ollama):", check_port("127.0.0.1", 11434))
print("Port 8000 (Django):", check_port("127.0.0.1", 8000))
print("Port 3000 (Next.js):", check_port("127.0.0.1", 3000))

# Check Ollama tags if running
if check_port("127.0.0.1", 11434):
    import urllib.request
    import json
    try:
        req = urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=3)
        data = json.loads(req.read().decode('utf-8'))
        print("Ollama Models:", [m.get('name') for m in data.get('models', [])])
    except Exception as e:
        print("Ollama API tags error:", e)
else:
    print("Ollama API not reachable on 127.0.0.1:11434")

try:
    import imageio_ffmpeg
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    print("imageio_ffmpeg exe:", ffmpeg_exe)
    res = subprocess.run([ffmpeg_exe, "-version"], capture_output=True, text=True)
    print("FFmpeg version line:", res.stdout.splitlines()[0] if res.stdout else "unknown")
except Exception as e:
    print("imageio_ffmpeg error:", e)

# Check Ollama executable on system
ollama_exe = shutil.which("ollama") or (r"C:\Users\Kunal Kumar\AppData\Local\Programs\Ollama\ollama.exe" if os.path.exists(r"C:\Users\Kunal Kumar\AppData\Local\Programs\Ollama\ollama.exe") else None)
print("Ollama executable:", ollama_exe)
if ollama_exe:
    try:
        res = subprocess.run([ollama_exe, "--version"], capture_output=True, text=True)
        print("Ollama CLI version:", res.stdout.strip() or res.stderr.strip())
        res_list = subprocess.run([ollama_exe, "list"], capture_output=True, text=True)
        print("Ollama local models from CLI:\n", res_list.stdout.strip())
    except Exception as e:
        print("Ollama CLI check error:", e)

# Check OAuth Credentials
from pathlib import Path
env_path = Path("backend/.env")
if env_path.exists():
    with open(env_path, "r", encoding="utf-8") as f:
        lines = f.readlines()
        has_client_id = any("GOOGLE_OAUTH_CLIENT_ID" in line and not line.strip().endswith("=") for line in lines)
        has_client_secret = any("GOOGLE_OAUTH_CLIENT_SECRET" in line and not line.strip().endswith("=") for line in lines)
        print("OAuth Client ID configured:", has_client_id)
        print("OAuth Client Secret configured:", has_client_secret)
else:
    print("backend/.env does not exist")
