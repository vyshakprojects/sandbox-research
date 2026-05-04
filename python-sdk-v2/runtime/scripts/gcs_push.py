#!/usr/bin/env python3
"""
GCS Push Script - Push files from local directory to Google Cloud Storage with versioning.
"""

import argparse
import json
import os
import sys
import time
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

def create_versioned_filename(original_path: str, version_strategy: str = "timestamp") -> str:
    """Create a versioned filename for GCS uploads."""
    if version_strategy == "timestamp":
        timestamp = int(time.time())
        name, ext = os.path.splitext(original_path)
        return f"{name}_{timestamp}{ext}"
    elif version_strategy == "directory":
        timestamp = int(time.time())
        return f"versions/{timestamp}/{original_path}"
    else:
        return original_path

def push_to_gcs(gcs_path: str, local_path: str, project_id: str = None, version_strategy: str = "timestamp"):
    """Push files from local directory to GCS with versioning."""
    try:
        # Validate local path
        safe_local_path = get_safe_path(local_path)
        
        if not os.path.isdir(safe_local_path):
            raise ValueError("Local path not found")
        
        # Parse GCS path
        bucket_name, prefix = parse_gcs_path(gcs_path)
        
        # Initialize GCS client
        if project_id:
            client = storage.Client(project=project_id)
        else:
            client = storage.Client()
        
        bucket = client.bucket(bucket_name)
        
        files_pushed = 0
        files_errored = 0
        push_details = []
        
        # Walk through local directory
        for root, dirs, files in os.walk(safe_local_path):
            for file in files:
                local_file_path = os.path.join(root, file)
                relative_path = os.path.relpath(local_file_path, safe_local_path)
                gcs_file_path = prefix + relative_path
                
                try:
                    # Check if file exists in GCS and create version if needed
                    blob = bucket.blob(gcs_file_path)
                    if blob.exists():
                        # Create versioned filename
                        versioned_path = prefix + create_versioned_filename(
                            relative_path, 
                            version_strategy
                        )
                        blob = bucket.blob(versioned_path)
                    
                    # Upload file
                    blob.upload_from_filename(local_file_path)
                    files_pushed += 1
                    push_details.append({
                        "file_path": relative_path,
                        "status": "pushed",
                        "gcs_path": blob.name,
                        "file_size": os.path.getsize(local_file_path)
                    })
                    
                except Exception as e:
                    files_errored += 1
                    push_details.append({
                        "file_path": relative_path,
                        "status": "error",
                        "error": str(e)
                    })
        
        result = {
            "success": files_errored == 0,
            "message": f"Pushed {files_pushed} files, {files_errored} errors",
            "files_pushed": files_pushed,
            "files_errored": files_errored,
            "push_details": push_details
        }
        
    except Exception as e:
        result = {
            "success": False,
            "message": f"Push failed: {str(e)}"
        }
    
    print(json.dumps(result))

def main():
    """Main function."""
    parser = argparse.ArgumentParser(description="Push files from local directory to GCS")
    parser.add_argument("--gcs-path", required=True, help="GCS path in format gs://bucket/path")
    parser.add_argument("--local-path", required=True, help="Local directory path")
    parser.add_argument("--project-id", help="GCP project ID")
    parser.add_argument("--version-strategy", default="timestamp", 
                       choices=["timestamp", "directory", "none"], 
                       help="Versioning strategy for files")
    
    args = parser.parse_args()
    
    push_to_gcs(args.gcs_path, args.local_path, args.project_id, args.version_strategy)

if __name__ == "__main__":
    main()
