#!/usr/bin/env python3
"""
Debug GCSFuse in gVisor
Tests basic gcsfuse functionality step by step.
"""

import subprocess
import os
import sys

print('🔍 DEBUGGING GCSFuse in gVisor')
print('='*50)

# Test 1: Check if gcsfuse binary exists
print('\n--- Test 1: Check gcsfuse binary ---')
try:
    result = subprocess.run(["which", "gcsfuse"], capture_output=True, text=True)
    print(f'gcsfuse location: {result.stdout.strip()}')
    if result.returncode == 0:
        print('✅ gcsfuse binary found')
    else:
        print('❌ gcsfuse binary not found')
        sys.exit(1)
except Exception as e:
    print(f'❌ Error checking gcsfuse: {e}')
    sys.exit(1)

# Test 2: Check gcsfuse version
print('\n--- Test 2: Check gcsfuse version ---')
try:
    result = subprocess.run(["gcsfuse", "--version"], capture_output=True, text=True)
    print(f'gcsfuse version: {result.stdout.strip()}')
    if result.returncode == 0:
        print('✅ gcsfuse version check passed')
    else:
        print(f'❌ gcsfuse version failed: {result.stderr}')
except Exception as e:
    print(f'❌ Error checking gcsfuse version: {e}')

# Test 3: Check mount directory
print('\n--- Test 3: Check mount directory ---')
mount_dir = "/mnt/gcs/test-debug"
try:
    os.makedirs(mount_dir, exist_ok=True)
    print(f'✅ Mount directory created: {mount_dir}')
    
    # Check permissions
    stat = os.stat(mount_dir)
    print(f'Mount directory permissions: {oct(stat.st_mode)}')
    print(f'Owner UID: {stat.st_uid}, GID: {stat.st_gid}')
except Exception as e:
    print(f'❌ Error creating mount directory: {e}')

# Test 4: Check if we can access GCS (list bucket)
print('\n--- Test 4: Test GCS access with gsutil ---')
try:
    result = subprocess.run([
        "gsutil", "ls", "gs://agent-sandbox-poc-6615/"
    ], capture_output=True, text=True, timeout=30)
    
    if result.returncode == 0:
        print('✅ GCS access working')
        print(f'Bucket contents: {result.stdout.strip()}')
    else:
        print(f'❌ GCS access failed: {result.stderr}')
except Exception as e:
    print(f'❌ Error testing GCS access: {e}')

# Test 5: Try basic gcsfuse mount
print('\n--- Test 5: Try basic gcsfuse mount ---')
try:
    cmd = [
        "gcsfuse",
        "--debug-gcs",
        "--debug-fuse",
        "agent-sandbox-poc-6615",
        mount_dir
    ]
    
    print(f'Running command: {" ".join(cmd)}')
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    
    print(f'Return code: {result.returncode}')
    print(f'STDOUT: {result.stdout}')
    print(f'STDERR: {result.stderr}')
    
    if result.returncode == 0:
        print('✅ gcsfuse mount successful')
        
        # Test 6: List mounted files
        print('\n--- Test 6: List mounted files ---')
        try:
            result = subprocess.run(["ls", "-la", mount_dir], capture_output=True, text=True)
            print(f'Mounted files: {result.stdout}')
        except Exception as e:
            print(f'❌ Error listing mounted files: {e}')
        
        # Test 7: Unmount
        print('\n--- Test 7: Unmount ---')
        try:
            result = subprocess.run(["fusermount", "-u", mount_dir], capture_output=True, text=True)
            if result.returncode == 0:
                print('✅ Unmount successful')
            else:
                print(f'❌ Unmount failed: {result.stderr}')
        except Exception as e:
            print(f'❌ Error unmounting: {e}')
    else:
        print('❌ gcsfuse mount failed')
        
except subprocess.TimeoutExpired:
    print('❌ gcsfuse mount timed out')
except Exception as e:
    print(f'❌ Error with gcsfuse mount: {e}')

# Test 8: Check system capabilities
print('\n--- Test 8: Check system capabilities ---')
try:
    # Check if we have necessary capabilities
    with open('/proc/self/status', 'r') as f:
        content = f.read()
        for line in content.split('\n'):
            if line.startswith('Cap'):
                print(line)
except Exception as e:
    print(f'❌ Error checking capabilities: {e}')

print('\n' + '='*50)
print('🔍 DEBUG COMPLETE')
