#!/usr/bin/env python3
"""
GCS Sync Script - Sync files between local directory and Google Cloud Storage.
"""

import argparse
import json
import os
import sys
import subprocess
from google.cloud import storage

def sync_gcs(gcs_path: str, local_path: str, project_id: str = None, direction: str = "both"):
    """Sync files between local directory and GCS."""
    try:
        results = {}
        
        if direction in ["pull", "both"]:
            # Pull from GCS using the pull script
            pull_cmd = [
                "python3", "/app/scripts/gcs_pull.py",
                "--gcs-path", gcs_path,
                "--local-path", local_path
            ]
            if project_id:
                pull_cmd.extend(["--project-id", project_id])
            
            pull_result = subprocess.run(pull_cmd, capture_output=True, text=True)
            if pull_result.returncode == 0:
                results["pull"] = json.loads(pull_result.stdout)
            else:
                results["pull"] = {
                    "success": False,
                    "message": f"Pull failed: {pull_result.stderr}"
                }
        
        if direction in ["push", "both"]:
            # Push to GCS using the push script
            push_cmd = [
                "python3", "/app/scripts/gcs_push.py",
                "--gcs-path", gcs_path,
                "--local-path", local_path
            ]
            if project_id:
                push_cmd.extend(["--project-id", project_id])
            
            push_result = subprocess.run(push_cmd, capture_output=True, text=True)
            if push_result.returncode == 0:
                results["push"] = json.loads(push_result.stdout)
            else:
                results["push"] = {
                    "success": False,
                    "message": f"Push failed: {push_result.stderr}"
                }
        
        # Determine overall success
        overall_success = all(
            result.get("success", False) for result in results.values()
        )
        
        result = {
            "success": overall_success,
            "message": f"Sync completed (direction: {direction})",
            "results": results
        }
        
    except Exception as e:
        result = {
            "success": False,
            "message": f"Sync failed: {str(e)}"
        }
    
    print(json.dumps(result))

def main():
    """Main function."""
    parser = argparse.ArgumentParser(description="Sync files between local directory and GCS")
    parser.add_argument("--gcs-path", required=True, help="GCS path in format gs://bucket/path")
    parser.add_argument("--local-path", required=True, help="Local directory path")
    parser.add_argument("--project-id", help="GCP project ID")
    parser.add_argument("--direction", default="both", 
                       choices=["pull", "push", "both"], 
                       help="Sync direction: pull (GCS→local), push (local→GCS), or both")
    
    args = parser.parse_args()
    
    sync_gcs(args.gcs_path, args.local_path, args.project_id, args.direction)

if __name__ == "__main__":
    main()
