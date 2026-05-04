#!/usr/bin/env python3
"""
GCS Pull Script - Pull files from Google Cloud Storage to local directory.
"""

import argparse
import json
import os
import sys
from google.cloud import storage
from google.cloud.exceptions import NotFound

def parse_gcs_path(gcs_path: str) -> tuple[str, str]:
    """Parse GCS path into bucket name and prefix."""
    if not gcs_path.startswith("gs://"):
        raise ValueError("GCS path must start with 'gs://'")
    
    path_without_gs = gcs_path[5:]  # Remove 'gs://'
    parts = path_without_gs.split("/", 1)
    
    bucket_name = parts[0]
    prefix = parts[1] if len(parts) > 1 else ""
    
    return bucket_name, prefix

def get_safe_path(path: str) -> str:
    """Validate and return safe local path."""
    # Only allow paths under /app or /tmp for security
    if not (path.startswith("/app/") or path.startswith("/tmp/")):
        raise ValueError("Access denied: Path must be under /app or /tmp")
    
    # Normalize path to prevent directory traversal
    return os.path.normpath(path)

def pull_from_gcs(gcs_path: str, local_path: str, project_id: str = None):
    """Pull files from GCS to local directory."""
    try:
        # Validate local path
        safe_local_path = get_safe_path(local_path)
        
        # Parse GCS path
        bucket_name, prefix = parse_gcs_path(gcs_path)
        
        # Create local directory
        os.makedirs(safe_local_path, exist_ok=True)
        
        # Initialize GCS client
        if project_id:
            client = storage.Client(project=project_id)
        else:
            client = storage.Client()
        
        bucket = client.bucket(bucket_name)
        blobs = list(bucket.list_blobs(prefix=prefix))
        
        files_pulled = 0
        
        for blob in blobs:
            # Skip directory markers
            if blob.name.endswith('/'):
                continue
                
            # Calculate local file path
            relative_path = blob.name[len(prefix):]
            if relative_path.startswith('/'):
                relative_path = relative_path[1:]
            
            local_file_path = os.path.join(safe_local_path, relative_path)
            
            # Create directory structure
            os.makedirs(os.path.dirname(local_file_path), exist_ok=True)
            
            # Download file
            blob.download_to_filename(local_file_path)
            files_pulled += 1
        
        result = {
            "success": True,
            "message": f"Pulled {files_pulled} files from GCS",
            "files_pulled": files_pulled,
            "local_path": safe_local_path
        }
        
    except Exception as e:
        result = {
            "success": False,
            "message": f"Pull failed: {str(e)}"
        }
    
    print(json.dumps(result))

def main():
    """Main function."""
    parser = argparse.ArgumentParser(description="Pull files from GCS to local directory")
    parser.add_argument("--gcs-path", required=True, help="GCS path in format gs://bucket/path")
    parser.add_argument("--local-path", required=True, help="Local directory path")
    parser.add_argument("--project-id", help="GCP project ID")
    
    args = parser.parse_args()
    
    pull_from_gcs(args.gcs_path, args.local_path, args.project_id)

if __name__ == "__main__":
    main()
