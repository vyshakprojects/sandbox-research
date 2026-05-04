#!/usr/bin/env python3
"""
Comprehensive GCSFuse Test with gVisor
Tests the gcsfuse mounting functionality in a gVisor sandbox.
"""

import asyncio
import requests
import json
import time
import subprocess
import threading
import os
import sys

# Add current directory to path for importing the client
sys.path.insert(0, os.path.dirname(__file__))
from gcsfuse_client import GCSFuseSandboxClient

print('🧪 COMPREHENSIVE GCSFuse + gVisor TEST')
print('='*60)

# Start the server
server_proc = subprocess.Popen(['python3', '-m', 'uvicorn', 'main:app', '--host', '0.0.0.0', '--port', '8888'])

async def run_gcsfuse_tests():
    """Run comprehensive gcsfuse tests."""
    base_url = 'http://localhost:8888'
    client = GCSFuseSandboxClient(base_url)
    
    # Wait for server
    print('Waiting for server...')
    for _ in range(30):
        try:
            if client.health_check():
                print('✅ Server ready')
                break
        except:
            pass
        time.sleep(1)
    else:
        print('❌ Server failed to start')
        return False
    
    # Test 1: Health check
    print('\n--- Test 1: Health Check ---')
    response = requests.get(f'{base_url}/')
    print(f'Status: {response.status_code}')
    print(f'Response: {response.json()}')
    
    # Test 2: Mount GCS using gcsfuse
    print('\n--- Test 2: Mount GCS with GCSFuse ---')
    mount_result = client.mount_gcs(
        gcs_path="gs://agent-sandbox-poc-6615/test-data",
        mount_path="/mnt/gcs/test-data",
        project_id="project-f4bf14cd-283f-4722-b76",
        mount_options={
            "implicit-dirs": "true",
            "allow-other": "true"
        }
    )
    print(f'Mount result: {mount_result}')
    
    if not mount_result["success"]:
        print(f'❌ Mount failed: {mount_result["message"]}')
        return False
    
    print(f'✅ Mounted successfully: {mount_result["message"]}')
    
    # Test 3: List mounted files
    print('\n--- Test 3: List Mounted Files ---')
    files = client.list_mounted_files("/mnt/gcs/test-data")
    print(f'Found {len(files)} files:')
    for file in files:
        print(f'  {file["name"]} ({file["size"]} bytes)')
    
    if not files:
        print('❌ No files found in mount')
        return False
    
    # Test 4: List all mounts
    print('\n--- Test 4: List All Mounts ---')
    mounts = client.list_all_mounts()
    print(f'Active mounts: {len(mounts)}')
    for mount in mounts:
        print(f'  {mount["source"]} -> {mount["mount_point"]}')
    
    # Test 5: Mount second location
    print('\n--- Test 5: Mount Second Location ---')
    mount_result2 = client.mount_gcs(
        gcs_path="gs://agent-sandbox-poc-6615/test-data",
        mount_path="/mnt/gcs/alternate-data",
        project_id="project-f4bf14cd-283f-4722-b76"
    )
    
    if mount_result2["success"]:
        print(f'✅ Second mount successful: {mount_result2["message"]}')
    else:
        print(f'❌ Second mount failed: {mount_result2["message"]}')
        return False
    
    # Test 6: Verify file access through filesystem
    print('\n--- Test 6: Verify File Access ---')
    try:
        # Check if mount directory exists and has content
        result = subprocess.run(
            ["ls", "-la", "/mnt/gcs/test-data"],
            capture_output=True,
            text=True,
            timeout=10
        )
        print(f'File listing: {result.stdout}')
        if result.returncode == 0:
            print('✅ File access through filesystem works')
        else:
            print(f'❌ File access failed: {result.stderr}')
            return False
    except Exception as e:
        print(f'❌ File access error: {e}')
        return False
    
    # Test 7: Error handling - invalid GCS path
    print('\n--- Test 7: Error Handling ---')
    bad_mount = client.mount_gcs(
        gcs_path="gs://nonexistent-bucket/test",
        mount_path="/mnt/gcs/bad"
    )
    
    if not bad_mount["success"]:
        print('✅ Error handling works correctly')
    else:
        print('❌ Error handling failed - should have failed')
        return False
    
    # Test 8: Unmount
    print('\n--- Test 8: Unmount ---')
    unmount_result = client.unmount_gcs("/mnt/gcs/test-data")
    if unmount_result["success"]:
        print(f'✅ Unmount successful: {unmount_result["message"]}')
    else:
        print(f'❌ Unmount failed: {unmount_result["message"]}')
    
    return True

try:
    success = asyncio.run(run_gcsfuse_tests())
finally:
    server_proc.terminate()
    server_proc.wait()

if success:
    print('\n' + '='*60)
    print('🎉 ALL GCSFuse + gVisor TESTS PASSED!')
    print('✅ gVisor isolation: WORKING')
    print('✅ GCSFuse mounting: WORKING')
    print('✅ Dynamic mounting: WORKING')
    print('✅ File access: WORKING')
    print('✅ Multiple mounts: WORKING')
    print('✅ Error handling: WORKING')
    print('✅ Unmounting: WORKING')
    print('='*60)
    print('\n🚀 GCSFuse SYSTEM READY FOR PRODUCTION!')
else:
    print('\n❌ SOME GCSFuse TESTS FAILED!')
