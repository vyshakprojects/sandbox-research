#!/usr/bin/env python3
"""
GCS List Script - List files in Google Cloud Storage path.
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

def list_gcs_files(gcs_path: str, project_id: str = None, recursive: bool = True):
    """List files in GCS path."""
    try:
        # Parse GCS path
        bucket_name, prefix = parse_gcs_path(gcs_path)
        
        # Initialize GCS client
        if project_id:
            client = storage.Client(project=project_id)
        else:
            client = storage.Client()
        
        bucket = client.bucket(bucket_name)
        
        # List blobs
        if recursive:
            blobs = list(bucket.list_blobs(prefix=prefix))
        else:
            # Non-recursive: only list immediate children
            blobs = list(bucket.list_blobs(prefix=prefix, delimiter="/"))
        
        files = []
        for blob in blobs:
            # Skip directory markers
            if blob.name.endswith('/'):
                continue
                
            relative_path = blob.name[len(prefix):] if prefix else blob.name
            if relative_path.startswith('/'):
                relative_path = relative_path[1:]
            
            files.append({
                "name": relative_path,
                "size": blob.size,
                "updated": blob.updated.isoformat() if blob.updated else None,
                "md5_hash": blob.md5_hash,
                "content_type": blob.content_type
            })
        
        result = {
            "success": True,
            "message": f"Listed {len(files)} files",
            "count": len(files),
            "files": files
        }
        
    except Exception as e:
        result = {
            "success": False,
            "message": f"List failed: {str(e)}"
        }
    
    print(json.dumps(result))

def main():
    """Main function."""
    parser = argparse.ArgumentParser(description="List files in GCS path")
    parser.add_argument("--gcs-path", required=True, help="GCS path in format gs://bucket/path")
    parser.add_argument("--project-id", help="GCP project ID")
    parser.add_argument("--recursive", action="store_true", default=True, help="List files recursively")
    parser.add_argument("--no-recursive", dest="recursive", action="store_false", help="List only immediate files")
    
    args = parser.parse_args()
    
    list_gcs_files(args.gcs_path, args.project_id, args.recursive)

if __name__ == "__main__":
    main()
