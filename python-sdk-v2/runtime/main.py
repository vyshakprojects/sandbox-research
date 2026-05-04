#!/usr/bin/env python3
"""
Enhanced Sandbox Runtime API with comprehensive GCS operations.
Supports pull, push, sync, list, and diff operations.
"""

import subprocess
import os
import shlex
import logging
import urllib.parse
import asyncio
import hashlib
import json
import time
from typing import Optional, List, Dict, Any

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel
from google.cloud import storage

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Data Models
class ExecuteRequest(BaseModel):
    """Request model for the /execute endpoint."""
    command: str

class ExecuteResponse(BaseModel):
    """Response model for the /execute endpoint."""
    stdout: str
    stderr: str
    exit_code: int

class GCSMountRequest(BaseModel):
    """Request model for GCS mount operations."""
    gcs_path: str
    mount_path: str
    project_id: Optional[str] = None
    sync_mode: str = "once"  # "once", "sync", "watch"

class GCSMountResponse(BaseModel):
    """Response model for GCS mount operations."""
    success: bool
    message: str
    files_synced: int
    mount_path: str

class GCSPullRequest(BaseModel):
    """Request model for GCS pull operations."""
    gcs_path: str
    local_path: str
    project_id: Optional[str] = None

class GCSPushRequest(BaseModel):
    """Request model for GCS push operations."""
    gcs_path: str
    local_path: str
    project_id: Optional[str] = None
    version_strategy: str = "timestamp"  # "timestamp" or "directory"

class GCSSyncRequest(BaseModel):
    """Request model for GCS sync operations."""
    gcs_path: str
    local_path: str
    project_id: Optional[str] = None
    direction: str = "both"  # "pull", "push", "both"

class GCSListRequest(BaseModel):
    """Request model for GCS list operations."""
    gcs_path: str
    project_id: Optional[str] = None
    recursive: bool = True

class GCSDiffRequest(BaseModel):
    """Request model for GCS diff operations."""
    gcs_path: str
    local_path: str
    project_id: Optional[str] = None

class FileChangeInfo(BaseModel):
    """Model for individual file change information."""
    file_path: str
    change_type: str  # "new", "modified", "deleted"
    old_hash: Optional[str] = None
    new_hash: Optional[str] = None
    file_size: int
    location: str  # "local", "gcs", "both"

class SyncState(BaseModel):
    """Model for tracking synchronization state."""
    local_path: str
    gcs_path: str
    last_sync_time: float
    tracked_files: Dict[str, Dict[str, Any]]  # file_path -> {hash, size, mod_time}

# Initialize FastAPI app
app = FastAPI(title="Enhanced Sandbox Runtime API", version="2.0.0")

# Global storage for sync states
sync_states: Dict[str, SyncState] = {}

def get_safe_path(file_path: str) -> str:
    """Sanitizes the file path to ensure it stays within /app or /tmp for testing."""
    # Allow /tmp for testing purposes
    allowed_bases = [os.path.realpath("/app"), os.path.realpath("/tmp")]
    
    # Remove leading slashes to ensure path is relative to allowed base
    clean_path = file_path.lstrip("/")
    
    # Try each allowed base directory
    for base_dir in allowed_bases:
        full_path = os.path.join(base_dir, clean_path)
        real_path = os.path.realpath(full_path)
        
        # Check if the real path is under the allowed base directory
        if real_path.startswith(base_dir):
            return real_path
    
    # If no valid path found, raise an error
    raise ValueError("Access denied: Path outside allowed directories")

# Helper functions for file operations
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

def get_file_info(file_path: str) -> Dict[str, Any]:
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

def parse_gcs_path(gcs_path: str) -> tuple[str, str]:
    """Parse gs:// URL into bucket name and prefix."""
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

# API Endpoints
@app.get("/")
async def root():
    """Health check endpoint with environment info."""
    return {
        "message": "Enhanced Sandbox Runtime API",
        "version": "2.0.0",
        "endpoints": [
            "GET /",
            "POST /execute",
            "POST /mount/gcs",
            "GET /mount/gcs/{path}",
            "GET /download/{path}",
            "GET /files/{path}",
            "POST /gcs/pull",
            "POST /gcs/push",
            "POST /gcs/sync",
            "POST /gcs/list",
            "POST /gcs/diff",
            "POST /gcs/sync-state",
            "DELETE /gcs/sync-state"
        ]
    }

@app.post("/execute", summary="Execute commands in sandbox")
async def execute_command(request: ExecuteRequest):
    """
    Execute a shell command in the sandbox environment.
    
    Args:
        request: ExecuteRequest with command to execute
        
    Returns:
        ExecuteResponse with stdout, stderr, and exit code
    """
    try:
        # Execute command with timeout
        result = subprocess.run(
            request.command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=30
        )
        
        return ExecuteResponse(
            stdout=result.stdout,
            stderr=result.stderr,
            exit_code=result.returncode
        )
    except subprocess.TimeoutExpired:
        raise HTTPException(status_code=408, detail="Command execution timeout")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Command execution failed: {str(e)}")

@app.post("/gcs/pull", summary="Pull files from GCS")
async def pull_from_gcs(request: GCSPullRequest):
    """
    Pull files from GCS to local directory.
    """
    try:
        # Validate local path
        local_path = get_safe_path(request.local_path)
    except ValueError:
        raise HTTPException(status_code=403, detail="Access denied")
    
    try:
        # Parse GCS path
        bucket_name, prefix = parse_gcs_path(request.gcs_path)
        
        # Create local directory
        os.makedirs(local_path, exist_ok=True)
        
        # Initialize GCS client
        if request.project_id:
            client = storage.Client(project=request.project_id)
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
            local_file_path = os.path.join(local_path, relative_path)
            
            # Create directory structure
            os.makedirs(os.path.dirname(local_file_path), exist_ok=True)
            
            # Download file
            blob.download_to_filename(local_file_path)
            files_pulled += 1
        
        return JSONResponse(status_code=200, content={
            "success": True,
            "message": f"Pulled {files_pulled} files from GCS",
            "files_pulled": files_pulled,
            "local_path": local_path
        })
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Pull failed: {str(e)}")

@app.post("/gcs/push", summary="Push files to GCS")
async def push_to_gcs(request: GCSPushRequest):
    """
    Push files from local directory to GCS with versioning.
    """
    try:
        # Validate local path
        local_path = get_safe_path(request.local_path)
    except ValueError:
        raise HTTPException(status_code=403, detail="Access denied")
    
    if not os.path.isdir(local_path):
        raise HTTPException(status_code=404, detail="Local path not found")
    
    try:
        # Parse GCS path
        bucket_name, prefix = parse_gcs_path(request.gcs_path)
        
        # Initialize GCS client
        if request.project_id:
            client = storage.Client(project=request.project_id)
        else:
            client = storage.Client()
        
        bucket = client.bucket(bucket_name)
        
        files_pushed = 0
        files_errored = 0
        push_details = []
        
        # Walk through local directory
        for root, dirs, files in os.walk(local_path):
            for file in files:
                local_file_path = os.path.join(root, file)
                relative_path = os.path.relpath(local_file_path, local_path)
                gcs_file_path = prefix + relative_path
                
                try:
                    # Check if file exists in GCS and create version if needed
                    blob = bucket.blob(gcs_file_path)
                    if blob.exists():
                        # Create versioned filename
                        versioned_path = prefix + create_versioned_filename(
                            relative_path, 
                            request.version_strategy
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
        
        return JSONResponse(status_code=200, content={
            "success": files_errored == 0,
            "message": f"Pushed {files_pushed} files, {files_errored} errors",
            "files_pushed": files_pushed,
            "files_errored": files_errored,
            "push_details": push_details
        })
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Push failed: {str(e)}")

@app.post("/gcs/sync", summary="Sync files between local and GCS")
async def sync_gcs(request: GCSSyncRequest):
    """
    Sync files between local directory and GCS.
    """
    try:
        # Validate local path
        local_path = get_safe_path(request.local_path)
    except ValueError:
        raise HTTPException(status_code=403, detail="Access denied")
    
    try:
        results = {}
        
        if request.direction in ["pull", "both"]:
            # Pull from GCS
            pull_request = GCSPullRequest(
                gcs_path=request.gcs_path,
                local_path=request.local_path,
                project_id=request.project_id
            )
            pull_result = await pull_from_gcs(pull_request)
            results["pull"] = pull_result.content
        
        if request.direction in ["push", "both"]:
            # Push to GCS
            push_request = GCSPushRequest(
                gcs_path=request.gcs_path,
                local_path=request.local_path,
                project_id=request.project_id
            )
            push_result = await push_to_gcs(push_request)
            results["push"] = push_result.content
        
        return JSONResponse(status_code=200, content={
            "success": True,
            "message": f"Sync completed (direction: {request.direction})",
            "results": results
        })
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Sync failed: {str(e)}")

@app.post("/gcs/list", summary="List files in GCS")
async def list_gcs_files(request: GCSListRequest):
    """
    List files in GCS path.
    """
    try:
        # Parse GCS path
        bucket_name, prefix = parse_gcs_path(request.gcs_path)
        
        # Initialize GCS client
        if request.project_id:
            client = storage.Client(project=request.project_id)
        else:
            client = storage.Client()
        
        bucket = client.bucket(bucket_name)
        blobs = list(bucket.list_blobs(prefix=prefix))
        
        files = []
        for blob in blobs:
            # Skip directory markers
            if blob.name.endswith('/'):
                continue
                
            relative_path = blob.name[len(prefix):] if prefix else blob.name
            
            files.append({
                "name": relative_path,
                "size": blob.size,
                "updated": blob.updated.isoformat() if blob.updated else None,
                "md5_hash": blob.md5_hash,
                "content_type": blob.content_type
            })
        
        return JSONResponse(status_code=200, content={
            "success": True,
            "files": files,
            "count": len(files)
        })
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"List failed: {str(e)}")

@app.post("/gcs/diff", summary="Compare local and GCS files")
async def diff_gcs_local(request: GCSDiffRequest):
    """
    Compare local files with GCS files and show differences.
    """
    try:
        # Validate local path
        local_path = get_safe_path(request.local_path)
    except ValueError:
        raise HTTPException(status_code=403, detail="Access denied")
    
    try:
        # Get local files
        local_files = {}
        if os.path.exists(local_path):
            for root, dirs, files in os.walk(local_path):
                for file in files:
                    file_path = os.path.join(root, file)
                    relative_path = os.path.relpath(file_path, local_path)
                    local_files[relative_path] = get_file_info(file_path)
        
        # Get GCS files
        bucket_name, prefix = parse_gcs_path(request.gcs_path)
        
        if request.project_id:
            client = storage.Client(project=request.project_id)
        else:
            client = storage.Client()
        
        bucket = client.bucket(bucket_name)
        blobs = list(bucket.list_blobs(prefix=prefix))
        
        gcs_files = {}
        for blob in blobs:
            if blob.name.endswith('/'):
                continue
            relative_path = blob.name[len(prefix):] if prefix else blob.name
            gcs_files[relative_path] = {
                "hash": blob.md5_hash,
                "size": blob.size,
                "mod_time": blob.updated.timestamp() if blob.updated else 0
            }
        
        # Compare files
        differences = []
        
        # Check for files only in local
        for path, info in local_files.items():
            if path not in gcs_files:
                differences.append({
                    "file_path": path,
                    "change_type": "local_only",
                    "location": "local",
                    "file_size": info["size"]
                })
            elif info["hash"] != gcs_files[path]["hash"]:
                differences.append({
                    "file_path": path,
                    "change_type": "modified",
                    "location": "both",
                    "local_hash": info["hash"],
                    "gcs_hash": gcs_files[path]["hash"],
                    "file_size": info["size"]
                })
        
        # Check for files only in GCS
        for path, info in gcs_files.items():
            if path not in local_files:
                differences.append({
                    "file_path": path,
                    "change_type": "gcs_only",
                    "location": "gcs",
                    "file_size": info["size"]
                })
        
        return JSONResponse(status_code=200, content={
            "success": True,
            "differences": differences,
            "local_files_count": len(local_files),
            "gcs_files_count": len(gcs_files),
            "differences_count": len(differences)
        })
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Diff failed: {str(e)}")

@app.post("/gcs/sync-state", summary="Initialize sync state")
async def init_sync_state(local_path: str, gcs_path: str):
    """
    Initialize sync state for a local directory and GCS path.
    """
    try:
        # Validate local path
        full_path = get_safe_path(local_path)
    except ValueError:
        raise HTTPException(status_code=403, detail="Access denied")
    
    try:
        current_files = {}
        if os.path.exists(full_path):
            for root, dirs, files in os.walk(full_path):
                for file in files:
                    file_path = os.path.join(root, file)
                    rel_path = os.path.relpath(file_path, full_path)
                    current_files[rel_path] = get_file_info(file_path)
        
        sync_key = f"{full_path}:{gcs_path}"
        sync_states[sync_key] = SyncState(
            local_path=full_path,
            gcs_path=gcs_path,
            last_sync_time=time.time(),
            tracked_files=current_files
        )
        
        return JSONResponse(status_code=200, content={
            "message": "Sync state initialized",
            "tracked_files": len(current_files),
            "local_path": full_path,
            "gcs_path": gcs_path
        })
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Init sync state failed: {str(e)}")

@app.delete("/gcs/sync-state", summary="Clear sync state")
async def clear_sync_state(local_path: str, gcs_path: str):
    """
    Clear sync state for a local directory and GCS path.
    """
    try:
        # Validate local path
        full_path = get_safe_path(local_path)
    except ValueError:
        raise HTTPException(status_code=403, detail="Access denied")
    
    sync_key = f"{full_path}:{gcs_path}"
    if sync_key in sync_states:
        del sync_states[sync_key]
        return JSONResponse(status_code=200, content={
            "message": "Sync state cleared",
            "local_path": full_path,
            "gcs_path": gcs_path
        })
    else:
        return JSONResponse(status_code=200, content={
            "message": "No sync state found",
            "local_path": full_path,
            "gcs_path": gcs_path
        })

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8888)
