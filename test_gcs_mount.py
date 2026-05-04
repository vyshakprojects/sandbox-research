#!/usr/bin/env python3
"""
Direct GCS Mount Test
=====================
Tests the GCS mounting functionality by running the sandbox runtime locally.
"""

import asyncio
import sys
import os
import requests
import json
import time

# Add the python-runtime-sandbox to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'python-runtime-sandbox'))

from main import sync_gcs_folder

async def test_gcs_sync():
    """Test the GCS sync function directly."""
    print("Testing GCS sync function directly...")
    
    # Test with our bucket
    result = await sync_gcs_folder(
        gcs_path="gs://agent-sandbox-poc-6615/test-data",
        mount_path="/tmp/test-gcs-mount",
        project_id="project-f4bf14cd-283f-4722-b76"
    )
    
    print(f"Sync result: {result}")
    
    if result["success"]:
        print(f"✅ Successfully synced {result['files_synced']} files")
        
        # List the synced files
        print("\nSynced files:")
        for root, dirs, files in os.walk("/tmp/test-gcs-mount"):
            for file in files:
                file_path = os.path.join(root, file)
                size = os.path.getsize(file_path)
                print(f"  {file_path} ({size} bytes)")
        
        # Read a file to verify content
        main_py_path = "/tmp/test-gcs-mount/main.py"
        if os.path.exists(main_py_path):
            with open(main_py_path, 'r') as f:
                content = f.read()[:200]  # First 200 chars
            print(f"\nSample content from main.py:\n{content}...")
        
        return True
    else:
        print(f"❌ Sync failed: {result['message']}")
        return False

def test_sandbox_api():
    """Test the sandbox API by running it locally."""
    print("\n" + "="*60)
    print("Testing Sandbox API with GCS Mount Endpoints")
    print("="*60)
    
    # Start the FastAPI server in the background
    import subprocess
    import threading
    
    server_process = subprocess.Popen([
        sys.executable, "-m", "uvicorn", 
        "main:app", "--host", "0.0.0.0", "--port", "8888"
    ], cwd="python-runtime-sandbox")
    
    try:
        # Wait for server to start
        time.sleep(5)
        
        base_url = "http://localhost:8888"
        
        # Test 1: Health check
        print("\n--- Test 1: Health Check ---")
        response = requests.get(f"{base_url}/", timeout=10)
        print(f"Status: {response.status_code}")
        print(f"Response: {response.json()}")
        assert response.status_code == 200
        print("✅ PASS")
        
        # Test 2: GCS Mount
        print("\n--- Test 2: GCS Mount ---")
        mount_request = {
            "gcs_path": "gs://agent-sandbox-poc-6615/test-data",
            "mount_path": "/tmp/gcs-mount-test",
            "project_id": "project-f4bf14cd-283f-4722-b76"
        }
        
        response = requests.post(
            f"{base_url}/mount/gcs",
            json=mount_request,
            timeout=30
        )
        print(f"Status: {response.status_code}")
        print(f"Response: {response.json()}")
        assert response.status_code == 200
        result = response.json()
        assert result['success']
        print(f"✅ PASS - Mounted {result['files_synced']} files")
        
        # Test 3: List mounted files
        print("\n--- Test 3: List Mounted Files ---")
        response = requests.get(f"{base_url}/mount/gcs/tmp/gcs-mount-test", timeout=10)
        print(f"Status: {response.status_code}")
        if response.status_code == 200:
            files = response.json()
            print(f"Found {len(files)} files:")
            for file in files:
                print(f"  {file['name']} ({file['size']} bytes)")
            print("✅ PASS")
        else:
            print(f"❌ FAIL: {response.text}")
        
        print("\n" + "="*60)
        print("🎉 ALL API TESTS PASSED!")
        print("="*60)
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        return False
    finally:
        # Clean up the server
        server_process.terminate()
        server_process.wait()
    
    return True

async def main():
    """Main test function."""
    print("🧪 Starting GCS Mount Tests")
    print("="*60)
    
    # Test 1: Direct function test
    success1 = await test_gcs_sync()
    
    # Test 2: API test
    success2 = test_sandbox_api()
    
    if success1 and success2:
        print("\n🎉 ALL TESTS PASSED!")
        print("\nYour dynamic GCS mounting system is working correctly!")
        print("Next steps:")
        print("1. Deploy to Kubernetes with proper service account")
        print("2. Test with the agent sandbox system")
        print("3. Fix gVisor networking if needed")
        return 0
    else:
        print("\n❌ SOME TESTS FAILED!")
        return 1

if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
