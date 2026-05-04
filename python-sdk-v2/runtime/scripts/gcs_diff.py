#!/usr/bin/env python3
"""
GCS Diff Script - Compare local files with Google Cloud Storage files.
"""

import argparse
import hashlib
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

def calculate_file_hash(file_path: str) -> str:
    """Calculate MD5 hash of a file."""
    hash_md5 = hashlib.md5()
    try:
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_md5.update(chunk)
        return hash_md5.hexdigest()
    except Exception:
        return ""

def get_file_info(file_path: str) -> dict:
    """Get file information including hash, size, and modification time."""
    try:
        stat = os.stat(file_path)
        return {
            "hash": calculate_file_hash(file_path),
            "size": stat.st_size,
            "mod_time": stat.st_mtime
        }
    except Exception:
        return {
            "hash": "",
            "size": 0,
            "mod_time": 0
        }

def diff_gcs_local(gcs_path: str, local_path: str, project_id: str = None):
    """Compare local files with GCS files and show differences."""
    try:
        # Validate local path
        safe_local_path = get_safe_path(local_path)
        
        # Get local files
        local_files = {}
        if os.path.exists(safe_local_path):
            for root, dirs, files in os.walk(safe_local_path):
                for file in files:
                    file_path = os.path.join(root, file)
                    relative_path = os.path.relpath(file_path, safe_local_path)
                    local_files[relative_path] = get_file_info(file_path)
        
        # Get GCS files
        bucket_name, prefix = parse_gcs_path(gcs_path)
        
        if project_id:
            client = storage.Client(project=project_id)
        else:
            client = storage.Client()
        
        bucket = client.bucket(bucket_name)
        blobs = list(bucket.list_blobs(prefix=prefix))
        
        gcs_files = {}
        for blob in blobs:
            if blob.name.endswith('/'):
                continue
            relative_path = blob.name[len(prefix):] if prefix else blob.name
            if relative_path.startswith('/'):
                relative_path = relative_path[1:]
            gcs_files[relative_path] = {
                "hash": blob.md5_hash,
                "size": blob.size,
                "mod_time": blob.updated.timestamp() if blob.updated else 0
            }
        
        # Compare files
        differences = []
        
        # Files in local but not in GCS
        for file_path, local_info in local_files.items():
            if file_path not in gcs_files:
                differences.append({
                    "file": file_path,
                    "status": "local_only",
                    "message": "File exists locally but not in GCS"
                })
            else:
                gcs_info = gcs_files[file_path]
                if local_info["hash"] != gcs_info["hash"]:
                    differences.append({
                        "file": file_path,
                        "status": "modified",
                        "message": "File has different content",
                        "local_size": local_info["size"],
                        "gcs_size": gcs_info["size"]
                    })
        
        # Files in GCS but not in local
        for file_path in gcs_files:
            if file_path not in local_files:
                differences.append({
                    "file": file_path,
                    "status": "gcs_only",
                    "message": "File exists in GCS but not locally",
                    "gcs_size": gcs_files[file_path]["size"]
                })
        
        result = {
            "success": True,
            "message": f"Found {len(differences)} differences",
            "differences_count": len(differences),
            "local_files_count": len(local_files),
            "gcs_files_count": len(gcs_files),
            "differences": differences
        }
        
    except Exception as e:
        result = {
            "success": False,
            "message": f"Diff failed: {str(e)}"
        }
    
    print(json.dumps(result))

def main():
    """Main function."""
    parser = argparse.ArgumentParser(description="Compare local files with GCS files")
    parser.add_argument("--gcs-path", required=True, help="GCS path in format gs://bucket/path")
    parser.add_argument("--local-path", required=True, help="Local directory path")
    parser.add_argument("--project-id", help="GCP project ID")
    
    args = parser.parse_args()
    
    diff_gcs_local(args.gcs_path, args.local_path, args.project_id)

if __name__ == "__main__":
    main()
