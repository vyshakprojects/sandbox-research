#!/usr/bin/env python3
"""
GCS Helper Module for Sandbox Testing
Provides reusable functions for GCS operations in sandbox testing.
"""

import requests
import json
from typing import Dict, Any, Optional, List


class GCSHelper:
    """Helper class for GCS operations in sandbox testing"""
    
    @staticmethod
    def get_sync_script(bucket_name: str, prefix: str, mount_path: str, project_id: str) -> str:
        """
        Generate Python script for GCS sync to local directory.
        
        Args:
            bucket_name: GCS bucket name
            prefix: GCS prefix (folder path)
            mount_path: Local mount path
            project_id: GCP project ID
            
        Returns:
            Python script as string for execution in sandbox
        """
        return f"""
import os
from google.cloud import storage

bucket_name = "{bucket_name}"
prefix = "{prefix}"
mount_path = "{mount_path}"
project_id = "{project_id}"

client = storage.Client(project=project_id)
bucket = client.bucket(bucket_name)
blobs = list(bucket.list_blobs(prefix=prefix))

if not blobs:
    print(f"No files found in gs://{{bucket_name}}/{{prefix}}")
else:
    for blob in blobs:
        # Skip the prefix directory itself
        if blob.name == prefix:
            continue
        # Get relative path from prefix
        rel_path = blob.name[len(prefix):]
        if not rel_path:
            continue
        local_path = os.path.join(mount_path, rel_path)
        os.makedirs(os.path.dirname(local_path), exist_ok=True)
        blob.download_to_filename(local_path)
        print(f"Downloaded: {{blob.name}} -> {{local_path}}")

print("\\nSync complete!")
print(f"Files in {{mount_path}}:")
for root, dirs, files in os.walk(mount_path):
    for f in files:
        fpath = os.path.join(root, f)
        size = os.path.getsize(fpath)
        print(f"  {{fpath}} ({{size}} bytes)")
"""
    
    @staticmethod
    def create_mount_request(gcs_path: str, mount_path: str, project_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Create standardized mount request for GCS operations.
        
        Args:
            gcs_path: GCS path in format "gs://bucket/path"
            mount_path: Local mount path
            project_id: GCP project ID (optional)
            
        Returns:
            Dictionary representing mount request
        """
        request = {
            "gcs_path": gcs_path,
            "mount_path": mount_path
        }
        if project_id:
            request["project_id"] = project_id
        return request
    
    @staticmethod
    async def test_mount_workflow(base_url: str, gcs_path: str, mount_path: str, project_id: str) -> bool:
        """
        Complete mount test workflow including mount and file listing.
        
        Args:
            base_url: Base URL of sandbox runtime
            gcs_path: GCS path to mount
            mount_path: Local mount path
            project_id: GCP project ID
            
        Returns:
            True if test passes, False otherwise
        """
        # Create mount request
        mount_request = GCSHelper.create_mount_request(gcs_path, mount_path, project_id)
        
        # Perform mount
        response = requests.post(f'{base_url}/mount/gcs', json=mount_request, timeout=60)
        print(f'Mount status: {response.status_code}')
        
        if response.status_code != 200:
            print(f'❌ Mount failed: {response.text}')
            return False
            
        result = response.json()
        print(f'Mount result: {result}')
        
        if not result.get('success', False):
            print(f'❌ Mount unsuccessful: {result.get("message", "Unknown error")}')
            return False
            
        print(f'✅ Mounted {result.get("files_synced", 0)} files')
        
        # List mounted files
        files = GCSHelper.list_mounted_files(base_url, mount_path.lstrip('/'))
        if files is not None:
            print(f'Found {len(files)} files:')
            for file in files:
                print(f'  {file["name"]} ({file["size"]} bytes)')
            return True
        else:
            return False
    
    @staticmethod
    def list_mounted_files(base_url: str, mount_path: str) -> Optional[List[Dict[str, Any]]]:
        """
        List files in mounted GCS directory.
        
        Args:
            base_url: Base URL of sandbox runtime
            mount_path: Mount path (without leading slash)
            
        Returns:
            List of file information dictionaries or None if failed
        """
        response = requests.get(f'{base_url}/mount/gcs/{mount_path}')
        if response.status_code == 200:
            return response.json()
        else:
            print(f'❌ List failed: {response.text}')
            return None
    
    @staticmethod
    def verify_file_access(base_url: str, file_path: str) -> bool:
        """
        Verify file access through sandbox API.
        
        Args:
            base_url: Base URL of sandbox runtime
            file_path: Path to file (without leading slash)
            
        Returns:
            True if file accessible, False otherwise
        """
        try:
            response = requests.get(f'{base_url}/download/{file_path}')
            if response.status_code == 200:
                content = response.text[:100]
                print(f'✅ File accessible via API: {content}...')
                return True
            else:
                print(f'❌ File access via API failed: {response.status_code}')
                return False
        except Exception as e:
            print(f'❌ File access failed: {e}')
            return False
    
    @staticmethod
    def test_error_handling(base_url: str) -> bool:
        """
        Test error handling with invalid GCS path.
        
        Args:
            base_url: Base URL of sandbox runtime
            
        Returns:
            True if error handling works correctly, False otherwise
        """
        bad_request = {
            'gcs_path': 'invalid-path',
            'mount_path': '/app/bad'
        }
        response = requests.post(f'{base_url}/mount/gcs', json=bad_request)
        if response.status_code == 500:
            print('✅ Error handling works correctly')
            return True
        else:
            print(f'❌ Error handling failed: {response.status_code}')
            return False
    
    @staticmethod
    def parse_gcs_path(gcs_path: str) -> tuple[str, str]:
        """
        Parse gs:// URL into bucket name and prefix.
        
        Args:
            gcs_path: GCS path in format "gs://bucket/path"
            
        Returns:
            Tuple of (bucket_name, prefix)
        """
        if not gcs_path.startswith("gs://"):
            raise ValueError("GCS path must start with gs://")
        
        gcs_path = gcs_path[5:]  # Remove 'gs://'
        parts = gcs_path.split("/", 1)
        bucket_name = parts[0]
        prefix = parts[1] if len(parts) > 1 else ""
        
        # Ensure prefix ends with /
        if prefix and not prefix.endswith("/"):
            prefix += "/"
            
        return bucket_name, prefix
    
    @staticmethod
    def sync_gcs_to_local(bucket_name: str, prefix: str, mount_path: str, project_id: str) -> str:
        """
        Get the complete sync script for GCS to local directory.
        
        Args:
            bucket_name: GCS bucket name
            prefix: GCS prefix (folder path)
            mount_path: Local mount path
            project_id: GCP project ID
            
        Returns:
            Complete Python script as string
        """
        return GCSHelper.get_sync_script(bucket_name, prefix, mount_path, project_id)
    
    @staticmethod
    def create_push_request(gcs_path: str, local_path: str, project_id: Optional[str] = None, 
                           version_strategy: str = "timestamp") -> Dict[str, Any]:
        """
        Create a push request for GCS operations.
        
        Args:
            gcs_path: GCS path in format "gs://bucket/path"
            local_path: Local path to push from
            project_id: GCP project ID (optional)
            version_strategy: Versioning strategy ("timestamp" or "directory")
            
        Returns:
            Dictionary representing push request
        """
        return {
            "gcs_path": gcs_path,
            "local_path": local_path,
            "project_id": project_id,
            "version_strategy": version_strategy
        }
    
    @staticmethod
    def init_sync_state(base_url: str, local_path: str) -> Dict[str, Any]:
        """
        Initialize sync state for a local directory.
        
        Args:
            base_url: Base URL of sandbox runtime
            local_path: Local path to track
            
        Returns:
            Response from sync state initialization
        """
        response = requests.post(f'{base_url}/push/gcs/sync-state?local_path={local_path}')
        if response.status_code == 200:
            return response.json()
        else:
            raise Exception(f"Init sync state failed: {response.text}")
    
    @staticmethod
    def clear_sync_state(base_url: str, local_path: str) -> Dict[str, Any]:
        """
        Clear sync state for a local directory.
        
        Args:
            base_url: Base URL of sandbox runtime
            local_path: Local path to clear tracking for
            
        Returns:
            Response from sync state clearing
        """
        response = requests.delete(f'{base_url}/push/gcs/sync-state?local_path={local_path}')
        if response.status_code == 200:
            return response.json()
        else:
            raise Exception(f"Clear sync state failed: {response.text}")
    
    @staticmethod
    def get_sync_status(base_url: str, local_path: str) -> Dict[str, Any]:
        """
        Get sync status for a local directory.
        
        Args:
            base_url: Base URL of sandbox runtime
            local_path: Local path to get status for
            
        Returns:
            List of detected changes
        """
        response = requests.get(f'{base_url}/push/gcs/changes?local_path={local_path}')
        if response.status_code == 200:
            return response.json()
        else:
            raise Exception(f"Get sync status failed: {response.text}")
    
    @staticmethod
    def push_gcs_changes(base_url: str, gcs_path: str, local_path: str, 
                        project_id: Optional[str] = None, version_strategy: str = "timestamp") -> Dict[str, Any]:
        """
        Push changed files from local directory to GCS.
        
        Args:
            base_url: Base URL of sandbox runtime
            gcs_path: GCS path in format "gs://bucket/path"
            local_path: Local path to push from
            project_id: GCP project ID (optional)
            version_strategy: Versioning strategy ("timestamp" or "directory")
            
        Returns:
            Response from push operation
        """
        push_request = GCSHelper.create_push_request(gcs_path, local_path, project_id, version_strategy)
        response = requests.post(f'{base_url}/push/gcs/changes', json=push_request)
        if response.status_code == 200:
            return response.json()
        else:
            raise Exception(f"Push GCS changes failed: {response.text}")
    
    @staticmethod
    def list_gcs_changes(base_url: str, local_path: str) -> Dict[str, Any]:
        """
        List detected changes in local directory.
        
        Args:
            base_url: Base URL of sandbox runtime
            local_path: Local path to check for changes
            
        Returns:
            List of detected changes
        """
        return GCSHelper.get_sync_status(base_url, local_path)


# Convenience functions for direct usage
def create_mount_request(gcs_path: str, mount_path: str, project_id: Optional[str] = None) -> Dict[str, Any]:
    """Convenience function for creating mount requests"""
    return GCSHelper.create_mount_request(gcs_path, mount_path, project_id)


def parse_gcs_path(gcs_path: str) -> tuple[str, str]:
    """Convenience function for parsing GCS paths"""
    return GCSHelper.parse_gcs_path(gcs_path)


def get_sync_script(bucket_name: str, prefix: str, mount_path: str, project_id: str) -> str:
    """Convenience function for getting sync script"""
    return GCSHelper.get_sync_script(bucket_name, prefix, mount_path, project_id)

# Push functionality helper methods
def create_push_request(gcs_path: str, local_path: str, project_id: Optional[str] = None, 
                       version_strategy: str = "timestamp") -> Dict[str, Any]:
    """Create a push request for GCS operations."""
    return GCSHelper.create_push_request(gcs_path, local_path, project_id, version_strategy)

def init_sync_state(base_url: str, local_path: str) -> Dict[str, Any]:
    """Initialize sync state for a local directory."""
    return GCSHelper.init_sync_state(base_url, local_path)

def clear_sync_state(base_url: str, local_path: str) -> Dict[str, Any]:
    """Clear sync state for a local directory."""
    return GCSHelper.clear_sync_state(base_url, local_path)

def get_sync_status(base_url: str, local_path: str) -> Dict[str, Any]:
    """Get sync status for a local directory."""
    return GCSHelper.get_sync_status(base_url, local_path)
