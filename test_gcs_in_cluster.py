#!/usr/bin/env python3
"""
GCS Mount Test for Kubernetes Cluster
Tests the dynamic GCS mounting functionality within the cluster.
"""

import asyncio
import requests
import json
import time
import subprocess
import threading

async def test_gcs_mount():
    base_url = 'http://localhost:8888'
    
    # Wait for server to be ready
    print("Waiting for server to start...")
    for _ in range(30):
        try:
            response = requests.get(f'{base_url}/', timeout=5)
            if response.status_code == 200:
                print('✅ Server is ready')
                break
        except:
            pass
        time.sleep(1)
    else:
        print('❌ Server failed to start')
        return
    
    # Test 1: Health check
    print('\n--- Test 1: Health Check ---')
    response = requests.get(f'{base_url}/')
    print(f'Status: {response.status_code}')
    print(f'Response: {response.json()}')
    
    # Test 2: GCS Mount
    print('\n--- Test 2: GCS Mount ---')
    mount_request = {
        'gcs_path': 'gs://agent-sandbox-poc-6615/test-data',
        'mount_path': '/app/gcs-mount-test',
        'project_id': 'project-f4bf14cd-283f-4722-b76'
    }
    
    response = requests.post(f'{base_url}/mount/gcs', json=mount_request, timeout=60)
    print(f'Status: {response.status_code}')
    print(f'Response: {response.json()}')
    
    if response.status_code == 200:
        result = response.json()
        if result['success']:
            print(f'✅ Successfully mounted {result["files_synced"]} files')
            
            # Test 3: List mounted files
            print('\n--- Test 3: List Mounted Files ---')
            response = requests.get(f'{base_url}/mount/gcs/app/gcs-mount-test')
            if response.status_code == 200:
                files = response.json()
                print(f'Found {len(files)} files:')
                for file in files:
                    print(f'  {file["name"]} ({file["size"]} bytes)')
                print('✅ PASS')
            else:
                print(f'❌ List failed: {response.text}')
        else:
            print(f'❌ Mount failed: {result["message"]}')
    else:
        print(f'❌ Mount request failed: {response.text}')
    
    print('\n🎉 GCS Mount Test Complete!')

def main():
    print("🧪 Starting GCS Mount Test in Kubernetes Cluster")
    print("="*60)
    
    # Start the server in background
    print("Starting FastAPI server...")
    server_proc = subprocess.Popen([
        'python3', '-m', 'uvicorn', 'main:app', '--host', '0.0.0.0', '--port', '8888'
    ])
    
    try:
        # Run the test
        asyncio.run(test_gcs_mount())
    finally:
        # Clean up
        print("\nShutting down server...")
        server_proc.terminate()
        server_proc.wait()

if __name__ == "__main__":
    main()
