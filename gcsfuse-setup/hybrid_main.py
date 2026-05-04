import subprocess
import os
import shlex
import logging
import urllib.parse
import asyncio
from typing import Optional, List, Dict, Any

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

class ExecuteRequest(BaseModel):
    """Request model for the /execute endpoint."""
    command: str

class ExecuteResponse(BaseModel):
    """Response model for the /execute endpoint."""
    stdout: str
    stderr: str
    exit_code: int

class GCSMountRequest(BaseModel):
    """Request model for mounting GCS bucket/path."""
    gcs_path: str
    mount_path: str
    project_id: Optional[str] = None
    mount_method: Optional[str] = "auto"  # "auto", "sync", "gcsfuse"
    mount_options: Optional[Dict[str, str]] = None

class GCSMountResponse(BaseModel):
    """Response model for GCS mount operations."""
    success: bool
    message: str
    mount_path: str
    mount_method: str
    files_synced: Optional[int] = None

def get_safe_path(file_path: str) -> str:
    """Sanitizes the file path to ensure it stays within /app or /mnt."""
    allowed_bases = [os.path.realpath("/app"), os.path.realpath("/mnt")]
    
    clean_path = file_path.lstrip("/")
    
    for base_dir in allowed_bases:
        full_path = os.path.realpath(os.path.join(base_dir, clean_path))
        if os.path.commonpath([base_dir, full_path]) == base_dir:
            return full_path
    
    raise ValueError("Access denied: Path must be within /app or /mnt")

def is_gvisor_environment() -> bool:
    """Check if running in gVisor environment."""
    try:
        # Check for gVisor-specific files or environment variables
        if os.path.exists("/sys/devices/virtual/misc/vhost"):
            return True
        
        if os.environ.get("RUNTIME_CLASS") == "gvisor":
            return True
        
        # Check for gVisor-specific environment variables
        if os.environ.get("container") == "gvisor":
            return True
        
        # Try to detect gVisor by checking /proc/cpuinfo
        try:
            with open("/proc/cpuinfo", "r") as f:
                cpuinfo = f.read()
                if "gvisor" in cpuinfo.lower():
                    return True
        except:
            pass
        
        # Check for gVisor-specific mount points
        try:
            with open("/proc/mounts", "r") as f:
                mounts = f.read()
                if "gvisor" in mounts.lower():
                    return True
        except:
            pass
            
    except Exception as e:
        logging.error(f"Error detecting gVisor environment: {e}")
    
    return False

def is_gcsfuse_available() -> bool:
    """Check if gcsfuse binary is available and working."""
    try:
        result = subprocess.run(
            ["gcsfuse", "--version"],
            capture_output=True,
            text=True,
            timeout=5
        )
        return result.returncode == 0
    except:
        return False

async def mount_gcs_sync(gcs_path: str, mount_path: str, project_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Mount GCS using Python SDK sync (gVisor compatible).
    """
    try:
        # Parse gs:// URL
        if not gcs_path.startswith("gs://"):
            raise ValueError("GCS path must start with gs://")
        
        gcs_path = gcs_path[5:]  # Remove 'gs://'
        parts = gcs_path.split("/", 1)
        bucket_name = parts[0]
        prefix = parts[1] if len(parts) > 1 else ""
        
        # Ensure prefix ends with /
        if prefix and not prefix.endswith("/"):
            prefix += "/"
        
        # Create mount directory
        os.makedirs(mount_path, exist_ok=True)
        
        # Import GCS storage client
        from google.cloud import storage
        
        # Initialize client
        if project_id:
            client = storage.Client(project=project_id)
        else:
            client = storage.Client()
        
        # Get bucket and list blobs
        bucket = client.bucket(bucket_name)
        blobs = list(bucket.list_blobs(prefix=prefix))
        
        if not blobs:
            return {
                "success": False,
                "files_synced": 0,
                "total_size": 0,
                "message": f"No files found in gs://{bucket_name}/{prefix}"
            }
        
        files_synced = 0
        total_size = 0
        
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
            
            # Download file
            blob.download_to_filename(local_path)
            files_synced += 1
            total_size += blob.size
            
        return {
            "success": True,
            "files_synced": files_synced,
            "total_size": total_size,
            "message": f"Successfully synced {files_synced} files ({total_size} bytes)"
        }
        
    except Exception as e:
        return {
            "success": False,
            "files_synced": 0,
            "total_size": 0,
            "message": f"Sync failed: {str(e)}"
        }

async def mount_gcs_fuse(gcs_path: str, mount_path: str, project_id: Optional[str] = None, mount_options: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """
    Mount GCS using gcsfuse (non-gVisor environments).
    """
    try:
        # Parse gs:// URL
        if not gcs_path.startswith("gs://"):
            raise ValueError("GCS path must start with gs://")
        
        gcs_path = gcs_path[5:]  # Remove 'gs://'
        parts = gcs_path.split("/", 1)
        bucket_name = parts[0]
        gcs_subdir = parts[1] if len(parts) > 1 else ""
        
        # Create mount directory
        os.makedirs(mount_path, exist_ok=True)
        
        # Check if already mounted
        try:
            result = subprocess.run(
                ["findmnt", "-n", "-o", "TARGET", mount_path],
                capture_output=True,
                text=True,
                check=True
            )
            if result.stdout.strip() == mount_path:
                return {
                    "success": True,
                    "message": f"Already mounted at {mount_path}",
                    "mount_path": mount_path
                }
        except subprocess.CalledProcessError:
            pass  # Not mounted, continue
        
        # Build gcsfuse command
        cmd = ["gcsfuse"]
        
        # Add project ID if specified
        if project_id:
            cmd.extend(["--project", project_id])
        
        # Add mount options
        if mount_options:
            for key, value in mount_options.items():
                if value:
                    cmd.extend([f"--{key}", value])
                else:
                    cmd.append(f"--{key}")
        
        # Add bucket and mount point
        cmd.extend([bucket_name, mount_path])
        
        # Execute mount command
        logging.info(f"Running gcsfuse command: {' '.join(cmd)}")
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=30
        )
        
        if result.returncode != 0:
            return {
                "success": False,
                "message": f"gcsfuse failed: {result.stderr}"
            }
        
        # Navigate to subdirectory if specified
        if gcs_subdir:
            subdir_path = os.path.join(mount_path, gcs_subdir)
            if os.path.exists(subdir_path):
                # Create a symlink to the subdirectory for easier access
                link_path = f"{mount_path}_subdir"
                if os.path.exists(link_path):
                    os.unlink(link_path)
                os.symlink(subdir_path, link_path)
                return {
                    "success": True,
                    "message": f"Mounted gs://{bucket_name} at {mount_path}, subdir linked to {link_path}",
                    "mount_path": link_path
                }
        
        return {
            "success": True,
            "message": f"Successfully mounted gs://{bucket_name} at {mount_path}",
            "mount_path": mount_path
        }
        
    except Exception as e:
        return {
            "success": False,
            "message": f"Mount failed: {str(e)}"
        }

async def mount_gcs_auto(gcs_path: str, mount_path: str, project_id: Optional[str] = None, mount_options: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """
    Automatically choose the best mounting method based on environment.
    """
    if is_gvisor_environment():
        logging.info("gVisor environment detected, using Python SDK sync method")
        return await mount_gcs_sync(gcs_path, mount_path, project_id)
    elif is_gcsfuse_available():
        logging.info("gcsfuse available, using gcsfuse mount method")
        return await mount_gcs_fuse(gcs_path, mount_path, project_id, mount_options)
    else:
        logging.info("Falling back to Python SDK sync method")
        return await mount_gcs_sync(gcs_path, mount_path, project_id)

app = FastAPI(
    title="Hybrid GCS Mount Runtime",
    description="An API server for executing commands and dynamically mounting GCS with auto-detection.",
    version="3.0.0",
)

@app.get("/", summary="Health Check")
async def health_check():
    """A simple health check endpoint to confirm the server is running."""
    return {
        "status": "ok", 
        "message": "Hybrid GCS Mount Runtime is active.",
        "environment": "gvisor" if is_gvisor_environment() else "standard",
        "gcsfuse_available": is_gcsfuse_available()
    }

@app.post("/execute", summary="Execute a shell command", response_model=ExecuteResponse)
async def execute_command(request: ExecuteRequest):
    """
    Executes a shell command inside the sandbox and returns its output.
    """
    try:
        args = shlex.split(request.command)
        process = subprocess.run(
            args,
            capture_output=True,
            text=True,
            cwd="/app" 
        )
        return ExecuteResponse(
            stdout=process.stdout,
            stderr=process.stderr,
            exit_code=process.returncode
        )
    except Exception as e:
        return ExecuteResponse(
            stdout="",
            stderr=f"Failed to execute command: {str(e)}",
            exit_code=1
        )

@app.post("/mount/gcs", summary="Mount GCS with auto-detection", response_model=GCSMountResponse)
async def mount_gcs(request: GCSMountRequest):
    """
    Dynamically mount a GCS bucket using the best available method.
    """
    try:
        # Validate mount path is within allowed directories
        mount_full_path = get_safe_path(request.mount_path)
        
        # Choose mounting method
        if request.mount_method == "auto":
            result = await mount_gcs_auto(
                gcs_path=request.gcs_path,
                mount_path=mount_full_path,
                project_id=request.project_id,
                mount_options=request.mount_options
            )
            method_used = "auto"
        elif request.mount_method == "sync":
            result = await mount_gcs_sync(
                gcs_path=request.gcs_path,
                mount_path=mount_full_path,
                project_id=request.project_id
            )
            method_used = "sync"
        elif request.mount_method == "gcsfuse":
            result = await mount_gcs_fuse(
                gcs_path=request.gcs_path,
                mount_path=mount_full_path,
                project_id=request.project_id,
                mount_options=request.mount_options
            )
            method_used = "gcsfuse"
        else:
            raise HTTPException(status_code=400, detail="Invalid mount method. Use 'auto', 'sync', or 'gcsfuse'")
        
        if not result["success"]:
            raise HTTPException(status_code=500, detail=result["message"])
        
        return GCSMountResponse(
            success=True,
            message=result["message"],
            mount_path=request.mount_path,
            mount_method=method_used,
            files_synced=result.get("files_synced")
        )
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logging.error(f"Mount operation failed: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Mount operation failed: {str(e)}")

@app.get("/mount/gcs/{mount_path:path}", summary="List files in mounted GCS directory")
async def list_mounted_files(mount_path: str):
    """
    List files in a mounted GCS directory.
    """
    try:
        full_path = get_safe_path(mount_path)
    except ValueError:
        raise HTTPException(status_code=403, detail="Access denied")
    
    if not os.path.isdir(full_path):
        raise HTTPException(status_code=404, detail="Mount path not found")
    
    try:
        entries = []
        with os.scandir(full_path) as it:
            for entry in it:
                stats = entry.stat()
                entries.append({
                    "name": entry.name,
                    "size": stats.st_size,
                    "type": "directory" if entry.is_dir() else "file",
                    "mod_time": stats.st_mtime
                })
        return JSONResponse(status_code=200, content=entries)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"List files failed: {str(e)}")

@app.get("/environment", summary="Get environment information")
async def get_environment():
    """
    Get information about the current environment and available mounting methods.
    """
    return {
        "is_gvisor": is_gvisor_environment(),
        "gcsfuse_available": is_gcsfuse_available(),
        "recommended_method": "sync" if is_gvisor_environment() else "gcsfuse" if is_gcsfuse_available() else "sync"
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8888)
