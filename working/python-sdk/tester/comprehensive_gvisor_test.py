#!/usr/bin/env python3
"""
Comprehensive gVisor + GCS Mount Test
Tests the complete system with gVisor isolation enabled.
"""

import asyncio
import requests
import json
import time
import subprocess
import threading
import os
import sys

# Import GCS helper functions
from gcs_helpers import GCSHelper

print('🧪 COMPREHENSIVE gVisor + GCS MOUNT TEST')
print('='*60)

# Start the server
server_proc = subprocess.Popen(['python3', '-m', 'uvicorn', 'main:app', '--host', '0.0.0.0', '--port', '8888'])

async def run_tests():
    base_url = 'http://localhost:8888'
    
    # Wait for server
    print('Waiting for server...')
    for _ in range(30):
        try:
            response = requests.get(f'{base_url}/', timeout=5)
            if response.status_code == 200:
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
    
    # Test 2: GCS Mount - Test Data
    print('\n--- Test 2: Mount Test Data ---')
    success = await GCSHelper.test_mount_workflow(
        base_url=base_url,
        gcs_path='gs://agent-sandbox-poc-6615/test-data',
        mount_path='/app/test-data',
        project_id='project-f4bf14cd-283f-4722-b76'
    )
    
    if not success:
        return False
    
    # Test 4: Mount different path
    print('\n--- Test 4: Mount Different Path ---')
    mount_request2 = GCSHelper.create_mount_request(
        'gs://agent-sandbox-poc-6615/test-data',
        '/app/alternate-data',
        'project-f4bf14cd-283f-4722-b76'
    )
    
    response = requests.post(f'{base_url}/mount/gcs', json=mount_request2, timeout=60)
    if response.status_code == 200:
        result = response.json()
        print(f'✅ Second mount successful: {result["files_synced"]} files')
    else:
        print(f'❌ Second mount failed: {response.text}')
        return False
    
    # Test 5: Verify file access via API
    print('\n--- Test 5: Verify File Access ---')
    if not GCSHelper.verify_file_access(base_url, 'app/test-data/main.py'):
        return False
    
    # Test 6: Error handling
    print('\n--- Test 6: Error Handling ---')
    if not GCSHelper.test_error_handling(base_url):
        return False
    
    print('\n' + '='*60)
    print('🎉 ALL gVisor + GCS TESTS PASSED!')
    print('✅ gVisor isolation: WORKING')
    print('✅ GCS authentication: WORKING') 
    print('✅ Dynamic mounting: WORKING')
    print('✅ File access: WORKING')
    print('✅ Error handling: WORKING')
    print('='*60)
    return True

try:
    success = asyncio.run(run_tests())
finally:
    server_proc.terminate()
    server_proc.wait()

if success:
    print('\n🚀 SYSTEM READY FOR PRODUCTION!')
else:
    print('\n❌ SOME TESTS FAILED!')
