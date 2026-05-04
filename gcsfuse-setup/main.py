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

class GCSFuseMountRequest(BaseModel):
    """Request model for mounting GCS bucket/path using gcsfuse."""
    gcs_path: str
    mount_path: str
    project_id: Optional[str] = None
    mount_options: Optional[Dict[str, str]] = None

class GCSFuseMountResponse(BaseModel):
    """Response model for GCSFuse mount operations."""
    success: bool
    message: str
    mount_path: str
    mount_type: str = "gcsfuse"

def get_safe_path(file_path: str) -> str:
    """Sanitizes the file path to ensure it stays within /app or /mnt."""
    allowed_bases = [os.path.realpath("/app"), os.path.realpath("/mnt")]
    
    clean_path = file_path.lstrip("/")
    
    for base_dir in allowed_bases:
        full_path = os.path.realpath(os.path.join(base_dir, clean_path))
        if os.path.commonpath([base_dir, full_path]) == base_dir:
            return full_path
    
    raise ValueError("Access denied: Path must be within /app or /mnt")

async def mount_gcsfuse(gcs_path: str, mount_path: str, project_id: Optional[str] = None, mount_options: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """
    Mount GCS bucket/path using gcsfuse.
    Returns mount statistics.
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

async def unmount_gcsfuse(mount_path: str) -> Dict[str, Any]:
    """
    Unmount gcsfuse mount.
    """
    try:
        result = subprocess.run(
            ["fusermount", "-u", mount_path],
            capture_output=True,
            text=True,
            timeout=10
        )
        
        if result.returncode != 0:
            return {
                "success": False,
                "message": f"Unmount failed: {result.stderr}"
            }
        
        return {
            "success": True,
            "message": f"Successfully unmounted {mount_path}"
        }
        
    except Exception as e:
        return {
            "success": False,
            "message": f"Unmount failed: {str(e)}"
        }

app = FastAPI(
    title="Agentic Sandbox Runtime with GCSFuse",
    description="An API server for executing commands and dynamically mounting GCS with gcsfuse.",
    version="2.0.0",
)

@app.get("/", summary="Health Check")
async def health_check():
    """A simple health check endpoint to confirm the server is running."""
    return {"status": "ok", "message": "Sandbox Runtime with GCSFuse is active."}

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

@app.post("/mount/gcsfuse", summary="Mount GCS using gcsfuse", response_model=GCSFuseMountResponse)
async def mount_gcs_fuse(request: GCSFuseMountRequest):
    """
    Dynamically mount a GCS bucket using gcsfuse.
    """
    try:
        # Validate mount path is within allowed directories
        mount_full_path = get_safe_path(request.mount_path)
        
        # Perform the mount
        result = await mount_gcsfuse(
            gcs_path=request.gcs_path,
            mount_path=mount_full_path,
            project_id=request.project_id,
            mount_options=request.mount_options
        )
        
        if not result["success"]:
            raise HTTPException(status_code=500, detail=result["message"])
        
        return GCSFuseMountResponse(
            success=True,
            message=result["message"],
            mount_path=request.mount_path
        )
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Mount operation failed: {str(e)}")

@app.delete("/mount/gcsfuse/{mount_path:path}", summary="Unmount GCS using gcsfuse")
async def unmount_gcs_fuse(mount_path: str):
    """
    Unmount a gcsfuse mount.
    """
    try:
        mount_full_path = get_safe_path(mount_path)
        result = await unmount_gcsfuse(mount_full_path)
        
        if not result["success"]:
            raise HTTPException(status_code=500, detail=result["message"])
        
        return JSONResponse(
            status_code=200,
            content={"success": True, "message": result["message"]}
        )
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unmount operation failed: {str(e)}")

@app.get("/mount/gcsfuse/{mount_path:path}", summary="List files in gcsfuse mount")
async def list_gcsfuse_files(mount_path: str):
    """
    List files in a gcsfuse-mounted directory.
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

@app.get("/mounts", summary="List all active mounts")
async def list_mounts():
    """
    List all active gcsfuse mounts.
    """
    try:
        result = subprocess.run(
            ["findmnt", "-t", "fuse.gcsfuse", "-n", "-o", "TARGET,SOURCE"],
            capture_output=True,
            text=True,
            check=True
        )
        
        mounts = []
        for line in result.stdout.strip().split('\n'):
            if line:
                target, source = line.split(' ')
                mounts.append({
                    "mount_point": target,
                    "source": source,
                    "type": "gcsfuse"
                })
        
        return JSONResponse(status_code=200, content=mounts)
    except subprocess.CalledProcessError:
        return JSONResponse(status_code=200, content=[])
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"List mounts failed: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8888)
