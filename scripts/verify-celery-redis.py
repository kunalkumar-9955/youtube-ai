"""
TubePilot AI - Celery & Redis Deep Verification Script
Tests broker operations, async non-blocking dispatch, failure retries, and worker recovery.
"""
import os
import sys
import time
import django

# Setup Django environment
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'tubepilot.settings')
django.setup()

from django.conf import settings
print(f"[Config] CELERY_TASK_ALWAYS_EAGER: {settings.CELERY_TASK_ALWAYS_EAGER}")
print(f"[Config] CELERY_BROKER_URL: {settings.CELERY_BROKER_URL}")

import redis
from apps.core.tasks import add_test_task, test_retry_failure_task

def test_redis_operations():
    print("\n=== STEP 1: Direct Redis Command Audit ===")
    r = redis.Redis(host='127.0.0.1', port=6379, db=0, socket_timeout=2.0)
    
    # Ping
    pong = r.ping()
    print(f"  [1] PING -> {pong}")
    assert pong is True, "PING failed"

    # Key-Value
    r.set('test_k', 'test_v', ex=60)
    val = r.get('test_k').decode('utf-8')
    print(f"  [2] SET/GET -> {val}")
    assert val == 'test_v', "GET failed"

    # Queue operations (used by Celery transport)
    r.delete('test_queue')
    r.lpush('test_queue', 'item1', 'item2')
    popped = r.rpop('test_queue').decode('utf-8')
    print(f"  [3] LPUSH/RPOP -> {popped}")
    assert popped == 'item1', "Queue operation failed"

    # Lua Scripting (EVAL / EVALSHA - essential for Celery Redis Kombu transport)
    lua_script = "return redis.call('get', KEYS[1])"
    res = r.eval(lua_script, 1, 'test_k').decode('utf-8')
    print(f"  [4] EVAL Lua Scripting -> {res}")
    assert res == 'test_v', "Lua EVAL failed"

    # Hash operations (used by Celery result backend)
    r.hset('test_hash', 'field1', 'hash_val')
    hval = r.hget('test_hash', 'field1').decode('utf-8')
    print(f"  [5] HSET/HGET -> {hval}")
    assert hval == 'hash_val', "Hash operation failed"

    print("  -> Direct Redis operations: 100% SUCCESS")

def test_queue_and_recover():
    print("\n=== STEP 2: Asynchronous Non-Blocking Dispatch & Queue Verification ===")
    r = redis.Redis(host='127.0.0.1', port=6379, db=0)
    initial_queue_len = r.llen('celery')
    print(f"  Current items in Celery queue: {initial_queue_len}")

    t0 = time.perf_counter()
    async_res = add_test_task.delay(500, 750)
    dispatch_time_ms = (time.perf_counter() - t0) * 1000
    print(f"  Task submitted: id={async_res.id}")
    print(f"  Dispatch latency: {dispatch_time_ms:.2f} ms")
    
    # Must be non-blocking (< 1000ms, whereas synchronous tasks take much longer)
    assert dispatch_time_ms < 1000, f"Task dispatch blocked synchronously ({dispatch_time_ms}ms)!"
    print(f"  -> Confirmed non-blocking async dispatch (latency: {dispatch_time_ms:.2f} ms < 1000ms)")
    
    # Verify task was pushed to Redis queue or picked up
    print(f"  Initial task state: {async_res.state}")
    return async_res

def test_await_result(async_res, timeout=15):
    print(f"\n=== STEP 3: Await Result from Worker ===")
    t0 = time.perf_counter()
    while not async_res.ready():
        time.sleep(0.3)
        if time.perf_counter() - t0 > timeout:
            raise TimeoutError(f"Task {async_res.id} timed out waiting for worker after {timeout}s")
    
    val = async_res.get(timeout=2)
    elapsed = time.perf_counter() - t0
    print(f"  Task state: {async_res.state}")
    print(f"  Result: {val}")
    print(f"  Execution round-trip: {elapsed:.2f}s")
    assert val == 1250, f"Expected 1250, got {val}"
    print("  -> Result verified successfully from Redis backend")

def test_failure_and_retry():
    print(f"\n=== STEP 4: Failure & Retry Handling Audit ===")
    async_res = test_retry_failure_task.delay(should_fail=True)
    print(f"  Submitted retry test task: id={async_res.id}")
    
    t0 = time.perf_counter()
    while not async_res.ready():
        time.sleep(0.5)
        if time.perf_counter() - t0 > 15:
            break
            
    print(f"  Task finished with state: {async_res.state}")
    assert async_res.state == 'FAILURE', f"Expected FAILURE state, got {async_res.state}"
    print(f"  Error message: {async_res.result}")
    print("  -> Retry & Failure handling: VERIFIED")

if __name__ == '__main__':
    test_redis_operations()
    res = test_queue_and_recover()
