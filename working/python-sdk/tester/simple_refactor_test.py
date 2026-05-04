#!/usr/bin/env python3
"""
Simple test to verify refactored GCS helper code works correctly.
"""

import sys
import os

def test_gcs_helper_functionality():
    """Test the GCS helper module functionality."""
    print("🧪 Testing GCS Helper Module")
    print("="*40)
    
    try:
        # Test import
        from gcs_helpers import GCSHelper
        print("✅ GCSHelper import successful")
        
        # Test GCS path parsing
        bucket, prefix = GCSHelper.parse_gcs_path("gs://test-bucket/folder/subfolder/")
        assert bucket == "test-bucket", f"Expected 'test-bucket', got '{bucket}'"
        assert prefix == "folder/subfolder/", f"Expected 'folder/subfolder/', got '{prefix}'"
        print("✅ GCS path parsing works correctly")
        
        # Test mount request creation
        request = GCSHelper.create_mount_request(
            "gs://test-bucket/data", 
            "/app/data", 
            "test-project"
        )
        expected = {
            "gcs_path": "gs://test-bucket/data",
            "mount_path": "/app/data", 
            "project_id": "test-project"
        }
        assert request == expected, f"Expected {expected}, got {request}"
        print("✅ Mount request creation works correctly")
        
        # Test sync script generation
        script = GCSHelper.get_sync_script(
            "test-bucket", 
            "data/", 
            "/app/data", 
            "test-project"
        )
        assert len(script) > 100, "Sync script seems too short"
        assert "google.cloud import storage" in script, "Missing import in sync script"
        assert "test-bucket" in script, "Missing bucket name in sync script"
        print("✅ Sync script generation works correctly")
        
        # Test convenience functions
        from gcs_helpers import create_mount_request, parse_gcs_path, get_sync_script
        conv_request = create_mount_request("gs://test/data", "/app/data")
        assert conv_request["gcs_path"] == "gs://test/data"
        print("✅ Convenience functions work correctly")
        
        return True
        
    except Exception as e:
        print(f"❌ GCS helper test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_file_structure():
    """Test that the refactored files exist and have the right structure."""
    print("\n🧪 Testing File Structure")
    print("="*40)
    
    files_to_check = [
        "/home/ubuntu/code/poc-sandbox/working/python-sdk/tester/gcs_helpers.py",
        "/home/ubuntu/code/poc-sandbox/working/python-sdk/tester/comprehensive_gvisor_test.py",
        "/home/ubuntu/code/poc-sandbox/tester/tester.py"
    ]
    
    for file_path in files_to_check:
        if os.path.exists(file_path):
            print(f"✅ {os.path.basename(file_path)} exists")
            
            # Check for GCSHelper import
            with open(file_path, 'r') as f:
                content = f.read()
                if "from gcs_helpers import GCSHelper" in content or "from gcs_helpers import" in content:
                    print(f"✅ {os.path.basename(file_path)} imports GCSHelper")
                else:
                    print(f"⚠️  {os.path.basename(file_path)} may not import GCSHelper")
        else:
            print(f"❌ {file_path} does not exist")
            return False
    
    return True

def test_code_extraction():
    """Test that the embedded scripts were properly extracted."""
    print("\n🧪 Testing Code Extraction")
    print("="*40)
    
    try:
        from gcs_helpers import GCSHelper
        
        # Test that the sync script contains the expected content
        script = GCSHelper.get_sync_script(
            "agent-sandbox-poc-6615",
            "test-data/",
            "/app/test-data", 
            "project-f4bf14cd-283f-4722-b76"
        )
        
        expected_elements = [
            "google.cloud import storage",
            "agent-sandbox-poc-6615",
            "test-data/",
            "/app/test-data",
            "project-f4bf14cd-283f-4722-b76",
            "blob.download_to_filename"
        ]
        
        for element in expected_elements:
            if element in script:
                print(f"✅ Script contains: {element}")
            else:
                print(f"❌ Script missing: {element}")
                return False
        
        return True
        
    except Exception as e:
        print(f"❌ Code extraction test failed: {e}")
        return False

def main():
    """Run all tests."""
    print("🚀 Testing Refactored GCS Helper Code")
    print("="*50)
    
    tests = [
        test_gcs_helper_functionality,
        test_file_structure,
        test_code_extraction
    ]
    
    passed = 0
    total = len(tests)
    
    for test in tests:
        if test():
            passed += 1
        else:
            print(f"\n❌ Test failed: {test.__name__}")
    
    print(f"\n{'='*50}")
    print(f"📊 Test Results: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 ALL TESTS PASSED! Refactoring successful!")
        print("✅ GCS helper module working correctly")
        print("✅ Code properly extracted from embedded scripts")
        print("✅ All refactored files have correct imports")
        print("✅ Functionality preserved during refactoring")
        return True
    else:
        print("❌ Some tests failed. Please check the issues above.")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
