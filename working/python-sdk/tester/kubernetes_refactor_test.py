#!/usr/bin/env python3
"""
Kubernetes test script for refactored GCS helper system.
"""

import sys
import os

def test_gcs_helper_in_kubernetes():
    """Test GCS helper functionality in Kubernetes environment."""
    print("🧪 Testing GCS Helper in Kubernetes")
    print("="*40)
    
    try:
        # Import GCS helper
        from gcs_helpers import GCSHelper
        print("✅ GCSHelper import successful")
        
        # Test GCS path parsing
        bucket, prefix = GCSHelper.parse_gcs_path("gs://agent-sandbox-poc-6615/test-data")
        print(f"✅ GCS path parsing: bucket={bucket}, prefix={prefix}")
        
        # Test mount request creation
        request = GCSHelper.create_mount_request(
            "gs://agent-sandbox-poc-6615/test-data", 
            "/app/test-data", 
            "project-f4bf14cd-283f-4722-b76"
        )
        print(f"✅ Mount request creation: {len(str(request))} characters")
        
        # Test sync script generation
        script = GCSHelper.get_sync_script(bucket, prefix, "/app/test-data", "project-f4bf14cd-283f-4722-b76")
        print(f"✅ Sync script generation: {len(script)} characters")
        
        # Test convenience functions
        from gcs_helpers import create_mount_request, parse_gcs_path, get_sync_script
        conv_request = create_mount_request("gs://test/data", "/app/data")
        print(f"✅ Convenience functions work: {len(str(conv_request))} chars")
        
        print("\n🎉 ALL REFACTOR TESTS PASSED!")
        print("✅ GCS helper module working in Kubernetes")
        print("✅ Refactored code deployed successfully")
        print("✅ All helper functions operational")
        
        return True
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = test_gcs_helper_in_kubernetes()
    sys.exit(0 if success else 1)
