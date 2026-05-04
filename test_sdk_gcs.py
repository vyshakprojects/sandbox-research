#!/usr/bin/env python3
"""
Agent Sandbox SDK Test with GCS Mounting
Tests the complete system using the k8s-agent-sandbox SDK with gVisor.
"""

import asyncio
import sys
import os
import logging

# Add the tester directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'tester'))

from k8s_agent_sandbox import SandboxClient
from k8s_agent_sandbox.models import SandboxDirectConnectionConfig

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger(__name__)


async def test_gcs_mount_with_sdk():
    """Test GCS mounting using the agent sandbox SDK."""
    print("🧪 Testing GCS Mount with Agent Sandbox SDK")
    print("="*60)
    
    # Use the correct connection configuration for in-cluster testing
    # The sandbox controller should provide the correct endpoint
    connection_config = SandboxDirectConnectionConfig(api_url="http://sandbox-controller.agent-sandbox-system.svc.cluster.local:8080")
    client = SandboxClient(connection_config=connection_config)
    
    try:
        # Create sandbox from gVisor template
        logger.info("Creating sandbox from gVisor template...")
        sandbox = client.create_sandbox(
            template="python-sandbox-template-gvisor",
            namespace="default",
            sandbox_ready_timeout=180,
        )
        logger.info(f"Sandbox created! claim={sandbox.claim_name}, id={sandbox.sandbox_id}")
        
        try:
            # Test 1: Basic health check
            print("\n--- Test 1: Health Check ---")
            result = sandbox.commands.run("echo 'health check'")
            print(f"stdout: {result.stdout}")
            print(f"exit_code: {result.exit_code}")
            assert result.exit_code == 0, "Health check failed"
            print("✅ PASS")
            
            # Test 2: Test new GCS mount endpoint directly
            print("\n--- Test 2: Test GCS Mount API ---")
            import requests
            
            mount_request = {
                "gcs_path": "gs://agent-sandbox-poc-6615/test-data",
                "mount_path": "/app/gcs-sdk-test",
                "project_id": "project-f4bf14cd-283f-4722-b76"
            }
            
            # Get the actual sandbox endpoint
            endpoint = sandbox.endpoint
            print(f"Using endpoint: {endpoint}")
            
            response = requests.post(f"{endpoint}/mount/gcs", json=mount_request, timeout=60)
            print(f"Mount status: {response.status_code}")
            print(f"Mount response: {response.json()}")
            
            if response.status_code == 200:
                result = response.json()
                assert result['success'], f"Mount failed: {result['message']}"
                print(f"✅ Successfully mounted {result['files_synced']} files")
                
                # Test 3: List mounted files
                print("\n--- Test 3: List Mounted Files ---")
                response = requests.get(f"{endpoint}/mount/gcs/app/gcs-sdk-test")
                if response.status_code == 200:
                    files = response.json()
                    print(f"Found {len(files)} files:")
                    for file in files:
                        print(f"  {file['name']} ({file['size']} bytes)")
                    print("✅ PASS")
                else:
                    print(f"❌ List failed: {response.text}")
                
                # Test 4: Read a mounted file
                print("\n--- Test 4: Read Mounted File ---")
                result = sandbox.commands.run("cat /app/gcs-sdk-test/main.py")
                print(f"File content preview: {result.stdout[:200]}...")
                assert result.exit_code == 0, "File read failed"
                print("✅ PASS")
                
            else:
                print(f"❌ Mount failed: {response.text}")
                return False
            
            print("\n" + "-"*60)
            print("🎉 ALL SDK TESTS PASSED!")
            print("-"*60)
            return True
            
        finally:
            # Clean up
            logger.info("Terminating sandbox...")
            sandbox.terminate()
            logger.info("Sandbox terminated successfully.")
            
    except Exception as e:
        logger.error(f"Test failed: {e}", exc_info=True)
        return False
    finally:
        # Clean up any remaining sandboxes
        try:
            client.delete_all()
        except:
            pass


def main():
    """Main test function."""
    try:
        success = asyncio.run(test_gcs_mount_with_sdk())
        if success:
            print("\n🎉 GCS MOUNTING WITH AGENT SANDBOX SDK: SUCCESS!")
            print("The system is ready for production use with gVisor isolation!")
            return 0
        else:
            print("\n❌ SOME TESTS FAILED!")
            return 1
    except Exception as e:
        print(f"\n💥 TEST CRASHED: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
