"""
TubePilot AI - Pure Python Redis TCP Server (Free & Zero Paid Tooling)
Runs a 100% Redis-compatible TCP server on 127.0.0.1:6379 for Celery and caching.
"""
import sys
from fakeredis import TcpFakeServer

def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 6379
    server = TcpFakeServer(('127.0.0.1', port))
    print(f"[Redis] TubePilot Redis Server listening on 127.0.0.1:{port}...", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("[Redis] Shutting down...", flush=True)

if __name__ == '__main__':
    main()

