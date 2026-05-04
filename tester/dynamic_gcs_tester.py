#!/usr/bin/env python3
"""
Dynamic GCS Mount Tester
========================
Tests the enhanced sandbox runtime with dynamic GCS mounting capabilities.
Uses the new /mount/gcs endpoint for runtime GCS folder mounting.

Usage:
  python dynamic_gcs_tester.py --template python-sandbox-template \
                               --gcs-bucket gs://agent-sandbox-poc-6615
"""

import argparse
import sys
import time
import logging
import requests
import json

from k8s_agent_sandbox import SandboxClient
from k8s_agent_sandbox.models import SandboxDirectConnectionConfig

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger(__name__)


def test_dynamic_gcs_mount(client, template, namespace, gcs_bucket):
    """
    Test dynamic GCS mounting using the new /mount/gcs endpoint.
    """
    print("\n" + "=" * 60)
    print("  DYNAMIC GCS MOUNT TEST")
    print(f"  GCS Bucket: {gcs_bucket}")
    print("=" * 60)

    logger.info(f"Creating sandbox from template '{template}'...")
    sandbox = client.create_sandbox(
        template=template,
        namespace=namespace,
        sandbox_ready_timeout=180,
    )
    logger.info(f"Sandbox created! claim={sandbox.claim_name}, id={sandbox.sandbox_id}")

    try:
        # Get sandbox endpoint
        endpoint = sandbox.endpoint
        logger.info(f"Sandbox endpoint: {endpoint}")

        # Test 1: Health check
        print("\n--- Test 1: Health Check ---")
        response = requests.get(f"{endpoint}/", timeout=30)
        print(f"Health check status: {response.status_code}")
        print(f"Response: {response.json()}")
        assert response.status_code == 200, "Health check failed"
        print("PASS")

        # Test 2: Mount GCS bucket test-data folder
        print("\n--- Test 2: Mount GCS test-data ---")
        mount_request = {
            "gcs_path": f"{gcs_bucket}/test-data",
            "mount_path": "/app/gcs-mount",
            "project_id": "project-f4bf14cd-283f-4722-b76"
        }
        
        response = requests.post(
            f"{endpoint}/mount/gcs",
            json=mount_request,
            timeout=60
        )
        print(f"Mount status: {response.status_code}")
        if response.status_code == 200:
            result = response.json()
            print(f"Files synced: {result['files_synced']}")
            print(f"Message: {result['message']}")
            assert result['success'], "Mount operation failed"
        else:
            print(f"Error response: {response.text}")
            raise Exception(f"Mount failed with status {response.status_code}")
        print("PASS")

        # Test 3: List mounted files
        print("\n--- Test 3: List Mounted Files ---")
        response = requests.get(f"{endpoint}/mount/gcs/gcs-mount", timeout=30)
        print(f"List status: {response.status_code}")
        if response.status_code == 200:
            files = response.json()
            print(f"Found {len(files)} files:")
            for file in files:
                print(f"  {file['name']} ({file['size']} bytes)")
            assert len(files) > 0, "No files found in mount"
        else:
            print(f"Error response: {response.text}")
            raise Exception(f"List files failed with status {response.status_code}")
        print("PASS")

        # Test 4: Read a mounted file
        print("\n--- Test 4: Read Mounted File ---")
        result = sandbox.commands.run("cat /app/gcs-mount/main.py")
        print(f"File content preview: {result.stdout[:200]}...")
        print(f"Exit code: {result.exit_code}")
        assert result.exit_code == 0, "File read failed"
        assert len(result.stdout.strip()) > 0, "File is empty"
        print("PASS")

        # Test 5: Mount different GCS path
        print("\n--- Test 5: Mount Different Path ---")
        mount_request2 = {
            "gcs_path": f"{gcs_bucket}/test-data",
            "mount_path": "/app/alternate-mount",
            "project_id": "project-f4bf14cd-283f-4722-b76"
        }
        
        response = requests.post(
            f"{endpoint}/mount/gcs",
            json=mount_request2,
            timeout=60
        )
        print(f"Second mount status: {response.status_code}")
        if response.status_code == 200:
            result = response.json()
            print(f"Files synced: {result['files_synced']}")
            assert result['success'], "Second mount operation failed"
        else:
            print(f"Error response: {response.text}")
            raise Exception(f"Second mount failed with status {response.status_code}")
        print("PASS")

        # Test 6: Verify both mounts exist
        print("\n--- Test 6: Verify Multiple Mounts ---")
        result1 = sandbox.commands.run("ls -la /app/gcs-mount/")
        result2 = sandbox.commands.run("ls -la /app/alternate-mount/")
        print(f"First mount files: {len(result1.stdout.splitlines())} entries")
        print(f"Second mount files: {len(result2.stdout.splitlines())} entries")
        assert result1.exit_code == 0 and result2.exit_code == 0, "Mount verification failed"
        print("PASS")

        print("\n" + "-" * 60)
        print("  DYNAMIC GCS MOUNT TEST: ALL TESTS PASSED!")
        print("-" * 60)

    finally:
        logger.info("Terminating sandbox...")
        sandbox.terminate()
        logger.info("Sandbox terminated successfully.")


def test_error_cases(client, template, namespace):
    """
    Test error cases for the dynamic mount functionality.
    """
    print("\n" + "=" * 60)
    print("  ERROR CASE TESTS")
    print("=" * 60)

    logger.info(f"Creating sandbox for error testing...")
    sandbox = client.create_sandbox(
        template=template,
        namespace=namespace,
        sandbox_ready_timeout=180,
    )

    try:
        endpoint = sandbox.endpoint

        # Test 1: Invalid GCS path
        print("\n--- Test 1: Invalid GCS Path ---")
        mount_request = {
            "gcs_path": "invalid-path",
            "mount_path": "/app/test"
        }
        
        response = requests.post(
            f"{endpoint}/mount/gcs",
            json=mount_request,
            timeout=30
        )
        print(f"Status: {response.status_code}")
        assert response.status_code == 400, "Should return 400 for invalid GCS path"
        print("PASS")

        # Test 2: Invalid mount path (outside /app)
        print("\n--- Test 2: Invalid Mount Path ---")
        mount_request = {
            "gcs_path": "gs://test-bucket/test",
            "mount_path": "/etc/test"
        }
        
        response = requests.post(
            f"{endpoint}/mount/gcs",
            json=mount_request,
            timeout=30
        )
        print(f"Status: {response.status_code}")
        assert response.status_code == 400, "Should return 400 for invalid mount path"
        print("PASS")

        print("\n" + "-" * 60)
        print("  ERROR CASE TESTS: ALL TESTS PASSED!")
        print("-" * 60)

    finally:
        sandbox.terminate()


def main():
    parser = argparse.ArgumentParser(description="Dynamic GCS Mount Tester")
    parser.add_argument(
        "--template",
        default="python-sandbox-template",
        help="SandboxTemplate name (default: python-sandbox-template)",
    )
    parser.add_argument(
        "--namespace",
        default="default",
        help="Kubernetes namespace (default: default)",
    )
    parser.add_argument(
        "--gcs-bucket",
        default="gs://agent-sandbox-poc-6615",
        help="GCS bucket to test with",
    )
    parser.add_argument(
        "--skip-error-tests",
        action="store_true",
        help="Skip error case tests",
    )
    args = parser.parse_args()

    # Use Direct connection with default API URL
    connection_config = SandboxDirectConnectionConfig(api_url="http://localhost:8080")
    client = SandboxClient(connection_config=connection_config)

    try:
        # Main dynamic mount test
        test_dynamic_gcs_mount(client, args.template, args.namespace, args.gcs_bucket)

        # Error case tests
        if not args.skip_error_tests:
            test_error_cases(client, args.template, args.namespace)

    except Exception as e:
        logger.error(f"Test failed: {e}", exc_info=True)
        sys.exit(1)
    finally:
        # Clean up any remaining sandboxes
        client.delete_all()

    print("\n" + "=" * 60)
    print("  ALL DYNAMIC GCS MOUNT TESTS COMPLETED SUCCESSFULLY!")
    print("=" * 60)


if __name__ == "__main__":
    main()
