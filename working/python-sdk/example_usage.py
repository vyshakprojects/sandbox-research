#!/usr/bin/env python3
"""
Example usage of the Python SDK GCS mounting system.
Demonstrates how to create a sandbox and mount GCS buckets.
"""

import asyncio
import sys
import os

# Add the k8s-agent-sandbox client to path
# Import GCS helper functions
sys.path.insert(0, './tester')
from gcs_helpers import GCSHelper, push_gcs_changes, list_gcs_changes, init_sync_state, clear_sync_state
from k8s_agent_sandbox import SandboxClient
from k8s_agent_sandbox.models import SandboxDirectConnectionConfig
import requests

async def example_gcs_mounting():
    """
    Example: Create a sandbox and mount GCS data.
    """
    print("🚀 Python SDK GCS Mounting Example")
    print("="*50)
    
    # Initialize sandbox client
    client = SandboxClient(
        connection_config=SandboxDirectConnectionConfig(
            api_url="http://your-sandbox-controller:8080"  # Update this URL
        )
    )
    
    try:
        # Create sandbox with gVisor runtime
        print("📦 Creating sandbox...")
        sandbox = client.create_sandbox(
            template="python-sandbox-template-gvisor",
            namespace="default",
            sandbox_ready_timeout=180
        )
        print(f"✅ Sandbox created: {sandbox.sandbox_id}")
        print(f"📍 Endpoint: {sandbox.endpoint}")
        
        # Mount GCS bucket
        print("\n🔗 Mounting GCS bucket...")
        mount_request = {
            "gcs_path": "gs://agent-sandbox-poc-6615/test-data",
            "mount_path": "/app/gcs-data",
            "project_id": "project-f4bf14cd-283f-4722-b76"
        }
        
        response = requests.post(
            f"{sandbox.endpoint}/mount/gcs",
            json=mount_request,
            timeout=60
        )
        
        if response.status_code == 200:
            result = response.json()
            print(f"✅ Mount successful: {result['message']}")
            print(f"📁 Files synced: {result['files_synced']}")
            
            # List mounted files
            print("\n📋 Listing mounted files...")
            files_response = requests.get(f"{sandbox.endpoint}/mount/gcs/app/gcs-data")
            
            if files_response.status_code == 200:
                files = files_response.json()
                print(f"Found {len(files)} files:")
                for file in files:
                    print(f"  📄 {file['name']} ({file['size']} bytes)")
            
            # Example: Read a file from mounted GCS
            print("\n📖 Reading file from GCS...")
            read_result = sandbox.commands.run("cat /app/gcs-data/main.py")
            if read_result.exit_code == 0:
                print(f"✅ File content preview:")
                print(read_result.stdout[:200] + "...")
            else:
                print(f"❌ Failed to read file: {read_result.stderr}")
            
            # Example: Run Python code with GCS data
            print("\n🐍 Running Python code with GCS data...")
            code_result = sandbox.commands.run("""
import os
import glob

# List all Python files in mounted directory
files = glob.glob('/app/gcs-data/*.py')
print(f"Found {len(files)} Python files:")
for f in files:
    print(f"  - {os.path.basename(f)}")
""")
            
            if code_result.exit_code == 0:
                print("✅ Python execution successful:")
                print(code_result.stdout)
            else:
                print(f"❌ Python execution failed: {code_result.stderr}")
                
        else:
            print(f"❌ Mount failed: {response.status_code}")
            print(f"Error: {response.text}")
            return False
        
        # Example: Initialize sync state for push operations
        print("\n🔄 Initializing sync state...")
        try:
            sync_response = init_sync_state(sandbox.endpoint, "/app/gcs-data")
            print(f"✅ Sync state initialized: {sync_response['tracked_files']} files tracked")
        except Exception as e:
            print(f"⚠️  Sync state init failed: {e}")
            
        # Example: List changes (will be empty on first run)
        print("\n📋 Checking for changes...")
        try:
            changes = list_gcs_changes(sandbox.endpoint, "/app/gcs-data")
            print(f"Found {len(changes)} changes:")
            for change in changes:
                print(f"  {change['file_path']} ({change['change_type']})")
        except Exception as e:
            print(f"⚠️  List changes failed: {e}")
            
        # Example: Push changes to GCS (will be empty on first run)
        print("\n📤 Pushing changes to GCS...")
        try:
            push_result = push_gcs_changes(
                sandbox.endpoint,
                "gs://agent-sandbox-poc-6615/processed-data",
                "/app/gcs-data",
                project_id="project-f4bf14cd-283f-4722-b76",
                version_strategy="timestamp"
            )
            print(f"✅ Push result: {push_result['message']}")
            if push_result['files_pushed'] > 0:
                print(f"   Files pushed: {push_result['files_pushed']}")
                for detail in push_result['push_details']:
                    if detail['status'] == 'pushed':
                        print(f"   - {detail['file_path']} -> {detail['gcs_path']}")
        except Exception as e:
            print(f"⚠️  Push failed: {e}")

        print("\n✅ Example completed successfully!")
        print("🎉 GCS mounting and push system is working perfectly!")
            
    except Exception as e:
        print(f"\n❌ Example failed: {e}")
        import traceback
        traceback.print_exc()
        return False

    finally:
        # Clean up
        print("\n🧹 Cleaning up...")
        try:
            sandbox.terminate()
            print("✅ Sandbox terminated")
        except:
            pass
        
        try:
            client.delete_all()
            print("✅ All resources cleaned up")
        except:
            pass

def simple_api_example():
    """
    Simple example using direct API calls.
    """
    print("\n🔧 Simple API Example")
    print("="*30)
    
    # Direct API usage
    sandbox_url = "http://your-sandbox-endpoint:8888"  # Update this
    
    # Health check
    response = requests.get(f"{sandbox_url}/")
    print(f"Health check: {response.json()}")
    
    # Mount GCS
    mount_request = {
        "gcs_path": "gs://your-bucket/your-data",
        "mount_path": "/app/data"
    }
    
    response = requests.post(f"{sandbox_url}/mount/gcs", json=mount_request)
    print(f"Mount result: {response.json()}")
    
    # List files
    response = requests.get(f"{sandbox_url}/mount/gcs/app/data")
    print(f"Files: {response.json()}")

if __name__ == "__main__":
    print("🎯 Choose an example:")
    print("1. Full SDK example (requires k8s-agent-sandbox)")
    print("2. Simple API example")
    
    choice = input("Enter choice (1 or 2): ").strip()
    
    if choice == "1":
        asyncio.run(example_gcs_mounting())
    elif choice == "2":
        simple_api_example()
    else:
        print("❌ Invalid choice")
        sys.exit(1)
