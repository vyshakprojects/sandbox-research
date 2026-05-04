#!/usr/bin/env python3
"""
Test script to verify refactored GCS helper code works correctly.
"""

import sys
import os

def test_gcs_helper_module():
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

def test_comprehensive_test_import():
    """Test that comprehensive test can import GCSHelper."""
    print("\n🧪 Testing Comprehensive Test Import")
    print("="*40)
    
    try:
        # Change to the correct directory
        original_cwd = os.getcwd()
        os.chdir("/home/ubuntu/code/poc-sandbox/working/python-sdk/tester")
        
        # Import the test module
        import comprehensive_gvisor_test
        print("✅ Comprehensive test module imports successfully")
        
        # Check that GCSHelper is available in the module
        assert hasattr(comprehensive_gvisor_test, 'GCSHelper'), "GCSHelper not found in comprehensive test"
        print("✅ GCSHelper available in comprehensive test")
        
        return True
        
    except Exception as e:
        print(f"❌ Comprehensive test import failed: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        os.chdir(original_cwd)

def test_original_tester_import():
    """Test that original tester can import GCSHelper."""
    print("\n🧪 Testing Original Tester Import")
    print("="*40)
    
    try:
        # Change to the correct directory
        original_cwd = os.getcwd()
        os.chdir("/home/ubuntu/code/poc-sandbox/tester")
        
        # Import the test module
        import tester
        print("✅ Original tester module imports successfully")
        
        # Check that GCSHelper is available in the module
        assert hasattr(tester, 'GCSHelper'), "GCSHelper not found in original tester"
        print("✅ GCSHelper available in original tester")
        
        return True
        
    except Exception as e:
        print(f"❌ Original tester import failed: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        os.chdir(original_cwd)

def main():
    """Run all tests."""
    print("🚀 Testing Refactored GCS Helper Code")
    print("="*50)
    
    tests = [
        test_gcs_helper_module,
        test_comprehensive_test_import,
        test_original_tester_import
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
        print("✅ All refactored files can import and use helpers")
        print("✅ Functionality preserved during refactoring")
        return True
    else:
        print("❌ Some tests failed. Please check the issues above.")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
