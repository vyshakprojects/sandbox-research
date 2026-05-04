#!/usr/bin/env python3
"""
Comprehensive tester for python-sdk-v2 with GCS operations.
Tests pull, push, sync, list, and diff operations using SandboxLocalTunnelConnectionConfig.
"""

import asyncio
import sys
import os
import time
import json
from pathlib import Path

# Add the k8s-agent-sandbox client to path
sys.path.insert(0, './k8s-agent-sandbox')

try:
    from k8s_agent_sandbox import SandboxClient
    from k8s_agent_sandbox.models import SandboxLocalTunnelConnectionConfig
except ImportError as e:
    print(f"❌ Failed to import k8s-agent-sandbox: {e}")
    print("Please install the k8s-agent-sandbox package:")
    print("pip install k8s-agent-sandbox")
    sys.exit(1)

from gcs_helper import EnhancedGCSHelper

# Configuration
PROJECT_ID = "project-f4bf14cd-283f-4722-b76"
GCS_BUCKET = "agent-sandbox-poc-6615"
GCS_TEST_PATH = f"gs://{GCS_BUCKET}/python-sdk-v2-test"
SANDBOX_TEMPLATE = "python-sdk-v2-template-gvisor"

class PythonSDKV2Tester:
    """Tester for python-sdk-v2 functionality."""
    
    def __init__(self):
        self.sandbox = None
        self.gcs_helper = None
        self.test_data_dir = "/app/test-data"
        
    async def setup_sandbox(self):
        """Create and initialize sandbox."""
        print("🚀 Setting up sandbox...")
        
        # Create sandbox configuration
        config = SandboxLocalTunnelConnectionConfig(
            sandbox_name=f"python-sdk-v2-test-{int(time.time())}",
            template_name=SANDBOX_TEMPLATE,
            namespace="default"
        )
        
        # Create sandbox client
        client = SandboxClient(config)
        
        # Create sandbox
        print("⏳ Creating sandbox...")
        self.sandbox = client.create_sandbox(SANDBOX_TEMPLATE, namespace="default")
        
        # Wait for sandbox to be ready
        print("⏳ Waiting for sandbox to be ready...")
        start_time = time.time()
        while time.time() - start_time < 120:
            try:
                status, message = self.sandbox.status()
                print(f"   Status: {status}, Message: {message}")
                if status == "SandboxReady":
                    break
            except Exception as e:
                print(f"   Checking status: {e}")
            time.sleep(5)
        else:
            raise Exception("Sandbox failed to become ready")
        
        print("✅ Sandbox is ready")
        
        # Initialize GCS helper
        # Get the correct base URL from the sandbox connection
        conn_strategy = self.sandbox.connector.get_conn_strategy()
        
        # Debug the connection strategy
        print(f"   Connection strategy type: {type(conn_strategy).__name__}")
        if hasattr(conn_strategy, 'local_port'):
            print(f"   Local port: {conn_strategy.local_port}")
        if hasattr(conn_strategy, 'port_forward_process'):
            print(f"   Port forward process: {conn_strategy.port_forward_process}")
        if hasattr(conn_strategy, 'config'):
            print(f"   Config: {conn_strategy.config}")
        
        # Use the sandbox client directly for command execution
        # The LocalTunnelConnectionStrategy handles all tunneling automatically
        print(f"   Using sandbox client for command execution")
        self.gcs_helper = EnhancedGCSHelper(
            sandbox=self.sandbox,
            project_id=PROJECT_ID
        )
        
        # Wait for runtime to be ready
        print("⏳ Waiting for runtime to be ready...")
        if not self.gcs_helper.wait_for_ready(timeout=60):
            raise Exception("Runtime failed to become ready")
        
        print("✅ Runtime is ready")
    
    def create_test_files_in_sandbox(self, file_prefix: str, count: int = 3):
        """Create test files in the sandbox."""
        print(f"📝 Creating {count} test files with prefix '{file_prefix}'...")
        
        for i in range(count):
            filename = f"{file_prefix}_file_{i+1}.txt"
            content = f"This is test file {i+1} created at {time.time()}\n"
            content += f"Prefix: {file_prefix}\n"
            content += f"Content line {i+1}\n"
            
            # Create file using sandbox command
            command = f"cat > {self.test_data_dir}/{filename} << 'EOF'\n{content}EOF"
            result = self.gcs_helper.execute_command(command)
            
            if not result.success:
                print(f"❌ Failed to create file {filename}: {result.message}")
                return False
        
        print(f"✅ Created {count} test files")
        return True
    
    def list_files_in_sandbox(self):
        """List files in the sandbox test directory."""
        print("📋 Listing files in sandbox...")
        
        command = f"ls -la {self.test_data_dir}/"
        result = self.gcs_helper.execute_command(command)
        
        if result.success:
            print("📁 Sandbox files:")
            print(result.data.get("stdout", ""))
            return True
        else:
            print(f"❌ Failed to list files: {result.message}")
            return False
    
    async def test_pull_operation(self):
        """Test pulling files from GCS."""
        print("\n" + "="*50)
        print("🔄 TESTING PULL OPERATION")
        print("="*50)
        
        # First, ensure test directory exists
        self.gcs_helper.execute_command(f"mkdir -p {self.test_data_dir}")
        
        # Pull files from GCS
        print(f"📥 Pulling files from {GCS_TEST_PATH}...")
        result = self.gcs_helper.pull_from_gcs(GCS_TEST_PATH, self.test_data_dir)
        
        if result.success:
            print(f"✅ Pull successful: {result.message}")
            if result.data:
                print(f"   Files pulled: {result.data.get('files_pulled', 0)}")
        else:
            print(f"❌ Pull failed: {result.message}")
            return False
        
        # List files after pull
        self.list_files_in_sandbox()
        
        return True
    
    async def test_list_operation(self):
        """Test listing files in GCS."""
        print("\n" + "="*50)
        print("📋 TESTING LIST OPERATION")
        print("="*50)
        
        print(f"📋 Listing files in {GCS_TEST_PATH}...")
        result = self.gcs_helper.list_gcs_files(GCS_TEST_PATH)
        
        if result.success:
            print(f"✅ List successful: {result.message}")
            if result.data and result.data.get("files"):
                print("📁 GCS files:")
                for file_info in result.data["files"]:
                    size = file_info.get("size", 0)
                    print(f"   {file_info['name']} ({size} bytes)")
            else:
                print("   No files found")
        else:
            print(f"❌ List failed: {result.message}")
            return False
        
        return True
    
    async def test_create_and_push(self):
        """Test creating files and pushing to GCS."""
        print("\n" + "="*50)
        print("📤 TESTING CREATE AND PUSH")
        print("="*50)
        
        # Create initial test files
        if not self.create_test_files_in_sandbox("initial", 3):
            return False
        
        # List files after creation
        self.list_files_in_sandbox()
        
        # Push files to GCS
        print(f"📤 Pushing files to {GCS_TEST_PATH}...")
        result = self.gcs_helper.push_to_gcs(GCS_TEST_PATH, self.test_data_dir)
        
        if result.success:
            print(f"✅ Push successful: {result.message}")
            if result.data:
                print(f"   Files pushed: {result.data.get('files_pushed', 0)}")
                print(f"   Files errored: {result.data.get('files_errored', 0)}")
        else:
            print(f"❌ Push failed: {result.message}")
            return False
        
        # List files in GCS after push
        await self.test_list_operation()
        
        return True
    
    async def test_sync_operation(self):
        """Test sync operation."""
        print("\n" + "="*50)
        print("🔄 TESTING SYNC OPERATION")
        print("="*50)
        
        # Create additional test files
        if not self.create_test_files_in_sandbox("sync", 2):
            return False
        
        # List files before sync
        print("📁 Files before sync:")
        self.list_files_in_sandbox()
        
        # Sync files (push direction)
        print(f"🔄 Syncing files to {GCS_TEST_PATH}...")
        result = self.gcs_helper.sync_gcs(GCS_TEST_PATH, self.test_data_dir, direction="push")
        
        if result.success:
            print(f"✅ Sync successful: {result.message}")
            if result.data and result.data.get("results"):
                for operation, op_result in result.data["results"].items():
                    print(f"   {operation}: {op_result.get('message', '')}")
        else:
            print(f"❌ Sync failed: {result.message}")
            return False
        
        # List files in GCS after sync
        await self.test_list_operation()
        
        return True
    
    async def test_diff_operation(self):
        """Test diff operation."""
        print("\n" + "="*50)
        print("🔍 TESTING DIFF OPERATION")
        print("="*50)
        
        # Create one more test file
        if not self.create_test_files_in_sandbox("diff", 1):
            return False
        
        # Compare local and GCS files
        print(f"🔍 Comparing local files with {GCS_TEST_PATH}...")
        result = self.gcs_helper.diff_gcs_local(GCS_TEST_PATH, self.test_data_dir)
        
        if result.success:
            print(f"✅ Diff successful: {result.message}")
            if result.data and result.data.get("differences"):
                print("📊 Differences found:")
                for diff in result.data["differences"]:
                    change_type = diff["change_type"]
                    location = diff["location"]
                    file_path = diff["file_path"]
                    print(f"   {file_path}: {change_type} ({location})")
            else:
                print("   No differences found")
        else:
            print(f"❌ Diff failed: {result.message}")
            return False
        
        return True
    
    async def test_final_push(self):
        """Test final push operation."""
        print("\n" + "="*50)
        print("📤 TESTING FINAL PUSH")
        print("="*50)
        
        # List final files
        print("📁 Final files in sandbox:")
        self.list_files_in_sandbox()
        
        # Push all files to GCS
        print(f"📤 Final push to {GCS_TEST_PATH}...")
        result = self.gcs_helper.push_to_gcs(GCS_TEST_PATH, self.test_data_dir)
        
        if result.success:
            print(f"✅ Final push successful: {result.message}")
            if result.data:
                print(f"   Files pushed: {result.data.get('files_pushed', 0)}")
        else:
            print(f"❌ Final push failed: {result.message}")
            return False
        
        # Final list in GCS
        await self.test_list_operation()
        
        return True
    
    async def cleanup(self):
        """Clean up sandbox."""
        print("\n🧹 Cleaning up...")
        
        if self.sandbox:
            try:
                self.sandbox.terminate()
                print("✅ Sandbox terminated")
            except Exception as e:
                print(f"⚠️  Failed to terminate sandbox: {e}")
    
    async def run_all_tests(self):
        """Run all tests in sequence."""
        print("🧪 PYTHON SDK V2 COMPREHENSIVE TEST")
        print("="*60)
        
        try:
            # Setup
            await self.setup_sandbox()
            
            # Test sequence
            tests = [
                ("Pull Operation", self.test_pull_operation),
                ("List Operation", self.test_list_operation),
                ("Create and Push", self.test_create_and_push),
                ("Sync Operation", self.test_sync_operation),
                ("Diff Operation", self.test_diff_operation),
                ("Final Push", self.test_final_push),
            ]
            
            passed = 0
            total = len(tests)
            
            for test_name, test_func in tests:
                print(f"\n🧪 Running: {test_name}")
                try:
                    if await test_func():
                        passed += 1
                        print(f"✅ {test_name} PASSED")
                    else:
                        print(f"❌ {test_name} FAILED")
                except Exception as e:
                    print(f"❌ {test_name} ERROR: {e}")
            
            # Summary
            print("\n" + "="*60)
            print("📊 TEST SUMMARY")
            print("="*60)
            print(f"Tests passed: {passed}/{total}")
            
            if passed == total:
                print("🎉 ALL TESTS PASSED!")
                print("✅ Python SDK v2 is working correctly!")
                print("✅ All GCS operations (pull, push, sync, list, diff) are functional!")
            else:
                print("❌ SOME TESTS FAILED!")
                return False
            
            return True
            
        except Exception as e:
            print(f"❌ Test suite failed: {e}")
            import traceback
            traceback.print_exc()
            return False
        
        finally:
            await self.cleanup()

async def main():
    """Main function."""
    print("🚀 Starting Python SDK v2 Test Suite")
    print(f"📦 GCS Bucket: {GCS_BUCKET}")
    print(f"🔧 Sandbox Template: {SANDBOX_TEMPLATE}")
    print(f"🏢 Project ID: {PROJECT_ID}")
    print()
    
    tester = PythonSDKV2Tester()
    success = await tester.run_all_tests()
    
    if success:
        print("\n🎉 TEST SUITE COMPLETED SUCCESSFULLY!")
        print("🚀 Python SDK v2 is ready for production use!")
    else:
        print("\n❌ TEST SUITE FAILED!")
        print("🔧 Please check the errors above and fix the issues.")
    
    return success

if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
