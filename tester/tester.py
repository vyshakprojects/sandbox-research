"""
Agent Sandbox POC Tester
========================
Uses the k8s-agent-sandbox Python SDK to:
  Part 1: Create a SandboxClaim, run 'echo hello world', terminate.
  Part 2: Dynamically mount (sync) a GCS folder into the sandbox at runtime.

Usage:
  # Part 1 only - create sandbox, run echo, terminate
  python tester.py --template python-sandbox-template

  # Part 2 - also mount a GCS folder dynamically
  python tester.py --template python-sandbox-template \
                   --gcs-folder gs://dev-gcs-poc/artifacts \
                   --mount-path /app/gcs-data
"""

import argparse
import sys
import time
import logging

from k8s_agent_sandbox import SandboxClient
from k8s_agent_sandbox.models import SandboxDirectConnectionConfig

# Import GCS helper functions
sys.path.insert(0, '../working/python-sdk/tester')
from gcs_helpers import GCSHelper

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger(__name__)


def wait_for_sandbox_ready(sandbox, timeout=120):
    """Poll until the sandbox reports SandboxReady."""
    start = time.monotonic()
    while time.monotonic() - start < timeout:
        status, msg = sandbox.status()
        logger.info(f"Sandbox status: {status} - {msg}")
        if status == "SandboxReady":
            return True
        time.sleep(3)
    raise TimeoutError(f"Sandbox did not become ready within {timeout}s")


def test_part1(client, template, namespace):
    """
    Part 1: Create a SandboxClaim, run 'echo hello world', and terminate.
    """
    print("\n" + "=" * 60)
    print("  PART 1: SandboxClaim Lifecycle Test")
    print("=" * 60)

    # Create sandbox from template (claims from warm pool if available)
    logger.info(f"Creating sandbox from template '{template}'...")
    sandbox = client.create_sandbox(
        template=template,
        namespace=namespace,
        sandbox_ready_timeout=180,
    )
    logger.info(f"Sandbox created! claim={sandbox.claim_name}, id={sandbox.sandbox_id}")

    try:
        # Test 1: Health check
        print("\n--- Test 1: Health Check ---")
        result = sandbox.commands.run("echo 'health check'")
        print(f"stdout: {result.stdout}")
        print(f"exit_code: {result.exit_code}")
        assert result.exit_code == 0, "Health check failed"
        print("PASS")

        # Test 2: Run echo hello world
        print("\n--- Test 2: Echo Hello World ---")
        result = sandbox.commands.run("echo 'hello world'")
        print(f"stdout: {result.stdout}")
        print(f"stderr: {result.stderr}")
        print(f"exit_code: {result.exit_code}")
        assert result.stdout.strip() == "hello world", f"Expected 'hello world', got '{result.stdout.strip()}'"
        assert result.exit_code == 0, "Echo command failed"
        print("PASS")

        # Test 3: Run a more complex command
        print("\n--- Test 3: Python version check ---")
        result = sandbox.commands.run("python3 --version")
        print(f"stdout: {result.stdout}")
        print(f"exit_code: {result.exit_code}")
        assert result.exit_code == 0, "Python version check failed"
        print("PASS")

        print("\n" + "-" * 60)
        print("  PART 1 RESULT: ALL TESTS PASSED!")
        print("-" * 60)

    finally:
        # Terminate - deletes the SandboxClaim and cleans up
        logger.info("Terminating sandbox...")
        sandbox.terminate()
        logger.info("Sandbox terminated successfully.")


def test_part2(client, template, namespace, gcs_folder, mount_path):
    """
    Part 2: Create a SandboxClaim and dynamically mount a GCS folder.
    The GCS folder is synced into the sandbox at runtime using
    google-cloud-storage Python SDK (installed in the Docker image).
    Access is via Workload Identity (IAM + service account, no JSON key).
    """
    print("\n" + "=" * 60)
    print("  PART 2: Dynamic GCS Folder Mount Test")
    print(f"  GCS folder: {gcs_folder}")
    print(f"  Mount path: {mount_path}")
    print("=" * 60)

    # Parse gs:// URL using helper
    bucket_name, prefix = GCSHelper.parse_gcs_path(gcs_folder)

    # GCP project ID (needed by storage.Client in sandbox pods)
    project_id = "project-f4bf14cd-283f-4722-b76"

    logger.info(f"Creating sandbox from template '{template}'...")
    sandbox = client.create_sandbox(
        template=template,
        namespace=namespace,
        sandbox_ready_timeout=180,
    )
    logger.info(f"Sandbox created! claim={sandbox.claim_name}, id={sandbox.sandbox_id}")

    try:
        # Step 1: Create the mount directory
        print("\n--- Step 1: Create mount directory ---")
        result = sandbox.commands.run(f"mkdir -p {mount_path}")
        print(f"exit_code: {result.exit_code}")
        assert result.exit_code == 0, "Failed to create mount directory"
        print("PASS")

        # Step 2: Dynamically sync GCS folder into the sandbox
        print(f"\n--- Step 2: Sync GCS folder {gcs_folder} -> {mount_path} ---")
        # Get sync script from helper
        sync_script = GCSHelper.get_sync_script(bucket_name, prefix, mount_path, project_id)
        # Execute the sync script inside the sandbox
        result = sandbox.commands.run(f"python3 -c '{sync_script}'")
        print(f"stdout:\n{result.stdout}")
        if result.stderr:
            print(f"stderr:\n{result.stderr}")
        print(f"exit_code: {result.exit_code}")
        assert result.exit_code == 0, f"GCS sync failed: {result.stderr}"
        print("PASS")

        # Step 3: Verify files are accessible
        print(f"\n--- Step 3: Verify files at {mount_path} ---")
        result = sandbox.commands.run(f"ls -la {mount_path}")
        print(f"stdout:\n{result.stdout}")
        assert result.exit_code == 0, "File listing failed"
        print("PASS")

        # Step 4: Read a file to verify content
        print(f"\n--- Step 4: Read file content ---")
        result = sandbox.commands.run(f"cat {mount_path}/artifact1.txt")
        print(f"Content: {result.stdout}")
        assert result.exit_code == 0, "File read failed"
        assert len(result.stdout.strip()) > 0, "File is empty"
        print("PASS")

        print("\n" + "-" * 60)
        print("  PART 2 RESULT: ALL TESTS PASSED!")
        print("-" * 60)

    finally:
        logger.info("Terminating sandbox...")
        sandbox.terminate()
        logger.info("Sandbox terminated successfully.")


def main():
    parser = argparse.ArgumentParser(description="Agent Sandbox POC Tester")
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
        "--gcs-folder",
        default=None,
        help="GCS folder to mount, e.g. gs://dev-gcs-poc/artifacts",
    )
    parser.add_argument(
        "--mount-path",
        default="/app/gcs-data",
        help="Path inside sandbox to mount GCS folder (default: /app/gcs-data)",
    )
    parser.add_argument(
        "--skip-part1",
        action="store_true",
        help="Skip Part 1 (basic lifecycle test)",
    )
    args = parser.parse_args()

    # Use Direct connection with default API URL
    connection_config = SandboxDirectConnectionConfig(api_url="http://localhost:8080")
    client = SandboxClient(connection_config=connection_config)

    try:
        # Part 1: Basic lifecycle test
        if not args.skip_part1:
            test_part1(client, args.template, args.namespace)

        # Part 2: Dynamic GCS mount
        if args.gcs_folder:
            test_part2(
                client,
                args.template,
                args.namespace,
                args.gcs_folder,
                args.mount_path,
            )
        elif not args.skip_part1:
            print("\n(Skipping Part 2 - no --gcs-folder provided)")

    except Exception as e:
        logger.error(f"Test failed: {e}", exc_info=True)
        sys.exit(1)
    finally:
        # Clean up any remaining sandboxes
        client.delete_all()

    print("\n" + "=" * 60)
    print("  ALL TESTS COMPLETED SUCCESSFULLY!")
    print("=" * 60)


if __name__ == "__main__":
    main()
