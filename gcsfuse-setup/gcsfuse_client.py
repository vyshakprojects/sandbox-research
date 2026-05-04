#!/usr/bin/env python3
"""
GCSFuse Enhanced Client for Agent Sandbox
Provides dynamic GCS mounting capabilities using gcsfuse.
"""

import requests
import json
import logging
from typing import Optional, Dict, Any, List
from dataclasses import dataclass

logger = logging.getLogger(__name__)

@dataclass
class GCSFuseMountInfo:
    """Information about a GCSFuse mount."""
    mount_path: str
    gcs_path: str
    mount_type: str = "gcsfuse"
    is_active: bool = True

class GCSFuseSandboxClient:
    """
    Enhanced sandbox client with GCSFuse mounting capabilities.
    """
    
    def __init__(self, sandbox_endpoint: str):
        """
        Initialize the GCSFuse client.
        
        Args:
            sandbox_endpoint: The endpoint URL of the sandbox (e.g., "http://10.0.1.20:8888")
        """
        self.sandbox_endpoint = sandbox_endpoint.rstrip('/')
        self.session = requests.Session()
        self.session.timeout = 30
    
    def mount_gcs(self, 
                  gcs_path: str, 
                  mount_path: str, 
                  project_id: Optional[str] = None,
                  mount_options: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        """
        Mount a GCS bucket/path using gcsfuse.
        
        Args:
            gcs_path: GCS path in format "gs://bucket/path/to/folder"
            mount_path: Local mount path (e.g., "/mnt/gcs/my-data")
            project_id: GCP project ID (optional)
            mount_options: Additional mount options for gcsfuse
        
        Returns:
            Mount result with success status and details
        """
        mount_request = {
            "gcs_path": gcs_path,
            "mount_path": mount_path,
            "project_id": project_id,
            "mount_options": mount_options or {}
        }
        
        try:
            response = self.session.post(
                f"{self.sandbox_endpoint}/mount/gcsfuse",
                json=mount_request,
                timeout=60
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to mount GCS: {e}")
            return {
                "success": False,
                "message": f"Mount request failed: {str(e)}"
            }
    
    def unmount_gcs(self, mount_path: str) -> Dict[str, Any]:
        """
        Unmount a GCSFuse mount.
        
        Args:
            mount_path: The mount path to unmount
        
        Returns:
            Unmount result
        """
        try:
            response = self.session.delete(
                f"{self.sandbox_endpoint}/mount/gcsfuse/{mount_path.lstrip('/')}",
                timeout=30
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to unmount GCS: {e}")
            return {
                "success": False,
                "message": f"Unmount request failed: {str(e)}"
            }
    
    def list_mounted_files(self, mount_path: str) -> List[Dict[str, Any]]:
        """
        List files in a mounted GCS directory.
        
        Args:
            mount_path: The mount path to list
        
        Returns:
            List of file/directory entries
        """
        try:
            response = self.session.get(
                f"{self.sandbox_endpoint}/mount/gcsfuse/{mount_path.lstrip('/')}",
                timeout=30
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to list mounted files: {e}")
            return []
    
    def list_all_mounts(self) -> List[Dict[str, Any]]:
        """
        List all active GCSFuse mounts.
        
        Returns:
            List of active mounts
        """
        try:
            response = self.session.get(
                f"{self.sandbox_endpoint}/mounts",
                timeout=30
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to list mounts: {e}")
            return []
    
    def health_check(self) -> bool:
        """
        Check if the sandbox runtime is healthy.
        
        Returns:
            True if healthy, False otherwise
        """
        try:
            response = self.session.get(f"{self.sandbox_endpoint}/", timeout=10)
            return response.status_code == 200
        except requests.exceptions.RequestException:
            return False

# Example usage functions
def mount_dataset_example(sandbox_endpoint: str) -> bool:
    """
    Example: Mount a dataset for ML training.
    """
    client = GCSFuseSandboxClient(sandbox_endpoint)
    
    # Check health first
    if not client.health_check():
        print("❌ Sandbox is not healthy")
        return False
    
    # Mount training data
    result = client.mount_gcs(
        gcs_path="gs://agent-sandbox-poc-6615/test-data",
        mount_path="/mnt/gcs/training-data",
        project_id="project-f4bf14cd-283f-4722-b76",
        mount_options={
            "implicit-dirs": "true",
            "allow-other": "true"
        }
    )
    
    if result["success"]:
        print(f"✅ Mounted successfully: {result['message']}")
        
        # List mounted files
        files = client.list_mounted_files("/mnt/gcs/training-data")
        print(f"📁 Found {len(files)} files:")
        for file in files[:5]:  # Show first 5 files
            print(f"  - {file['name']} ({file['size']} bytes)")
        
        return True
    else:
        print(f"❌ Mount failed: {result['message']}")
        return False

def mount_multiple_datasets_example(sandbox_endpoint: str) -> bool:
    """
    Example: Mount multiple datasets for different tasks.
    """
    client = GCSFuseSandboxClient(sandbox_endpoint)
    
    datasets = [
        {
            "gcs_path": "gs://agent-sandbox-poc-6615/test-data",
            "mount_path": "/mnt/gcs/datasets"
        },
        {
            "gcs_path": "gs://agent-sandbox-poc-6615/test-data",
            "mount_path": "/mnt/gcs/models"
        }
    ]
    
    success_count = 0
    for dataset in datasets:
        result = client.mount_gcs(
            gcs_path=dataset["gcs_path"],
            mount_path=dataset["mount_path"],
            project_id="project-f4bf14cd-283f-4722-b76"
        )
        
        if result["success"]:
            print(f"✅ Mounted {dataset['gcs_path']} -> {dataset['mount_path']}")
            success_count += 1
        else:
            print(f"❌ Failed to mount {dataset['gcs_path']}: {result['message']}")
    
    # List all mounts
    mounts = client.list_all_mounts()
    print(f"\n📊 Active mounts: {len(mounts)}")
    for mount in mounts:
        print(f"  - {mount['source']} -> {mount['mount_point']}")
    
    return success_count == len(datasets)

if __name__ == "__main__":
    # Example usage
    import sys
    
    if len(sys.argv) != 2:
        print("Usage: python3 gcsfuse_client.py <sandbox_endpoint>")
        sys.exit(1)
    
    endpoint = sys.argv[1]
    print(f"🧪 Testing GCSFuse client with endpoint: {endpoint}")
    
    # Run examples
    mount_dataset_example(endpoint)
    mount_multiple_datasets_example(endpoint)
