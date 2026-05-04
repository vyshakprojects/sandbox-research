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
    sync_mode: str = "once"  # "once", "sync", "watch"

class GCSMountResponse(BaseModel):
    """Response model for GCS mount operations."""
    success: bool
    message: str
    files_synced: int
    mount_path: str

def get_safe_path(file_path: str) -> str:
    """Sanitizes the file path to ensure it stays within /app or /tmp for testing."""
    # Allow /tmp for testing purposes
    allowed_bases = [os.path.realpath("/app"), os.path.realpath("/tmp")]
    
    # Remove leading slashes to ensure path is relative to allowed base
    clean_path = file_path.lstrip("/")
    
    # Try each allowed base directory
    for base_dir in allowed_bases:
        full_path = os.path.realpath(os.path.join(base_dir, clean_path))
        if os.path.commonpath([base_dir, full_path]) == base_dir:
            return full_path
    
    raise ValueError("Access denied: Path must be within /app or /tmp")

async def sync_gcs_folder(gcs_path: str, mount_path: str, project_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Sync a GCS folder to the local mount path.
    Returns sync statistics.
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
        
        bucket = client.bucket(bucket_name)
        blobs = list(bucket.list_blobs(prefix=prefix))
        
        files_synced = 0
        total_size = 0
        
        if not blobs:
            return {
                "success": True,
                "files_synced": 0,
                "total_size": 0,
                "message": f"No files found in gs://{bucket_name}/{prefix}"
            }
        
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

app = FastAPI(
    title="Agentic Sandbox Runtime",
    description="An API server for executing commands and managing files in a secure sandbox.",
    version="1.0.0",
)

@app.get("/", summary="Health Check")
async def health_check():
    """A simple health check endpoint to confirm the server is running."""
    return {"status": "ok", "message": "Sandbox Runtime is active."}

@app.post("/execute", summary="Execute a shell command", response_model=ExecuteResponse)
async def execute_command(request: ExecuteRequest):
    """
    Executes a shell command inside the sandbox and returns its output.
    Uses shlex.split for security to prevent shell injection.
    """
    try:
        # Split the command string into a list to safely pass to subprocess
        args = shlex.split(request.command)

        # Execute the command, always from the /app directory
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

@app.post("/upload", summary="Upload a file to the sandbox")
async def upload_file(file: UploadFile = File(...)):
    """
    Receives a file and saves it to the /app directory in the sandbox.
    """
    try:
        logging.info(f"--- UPLOAD_FILE CALLED: Attempting to save '{file.filename}' ---")
        file_path = os.path.join("/app", file.filename)

        with open(file_path, "wb") as f:
            f.write(await file.read())

        return JSONResponse(
            status_code=200,
            content={"message": f"File '{file.filename}' uploaded successfully."}
        )
    except Exception as e:
        logging.exception("An error occurred during file upload.") 
        return JSONResponse(
            status_code=500,
            content={"message": f"File upload failed: {str(e)}"}
        )

@app.get("/download/{encoded_file_path:path}", summary="Download a file from the sandbox")
async def download_file(encoded_file_path: str):
    """
    Downloads a specified file from the /app directory in the sandbox.
    """
    decoded_path = urllib.parse.unquote(encoded_file_path)
    try:
        full_path = get_safe_path(decoded_path)
    except ValueError:
        return JSONResponse(status_code=403, content={"message": "Access denied"})

    if os.path.isfile(full_path):
        return FileResponse(path=full_path, media_type='application/octet-stream', filename=decoded_path)
    return JSONResponse(status_code=404, content={"message": "File not found"})

@app.get("/list/{encoded_file_path:path}", summary="List files in a directory")
async def list_files(encoded_file_path: str):
    """
    Lists the contents of a directory under the /app directory in the sandbox.
    """
    decoded_path = urllib.parse.unquote(encoded_file_path)
    try:
        full_path = get_safe_path(decoded_path)
    except ValueError:
        return JSONResponse(status_code=403, content={"message": "Access denied"})

    if not os.path.isdir(full_path):
        return JSONResponse(status_code=404, content={"message": "Path is not a directory"})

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
        return JSONResponse(status_code=500, content={"message": f"List files failed: {str(e)}"})

@app.get("/exists/{encoded_file_path:path}", summary="Check if the relative path exists")
async def exists(encoded_file_path: str):
    """
    Checks if a specified file or directory exists under the /app directory in the sandbox.
    """
    decoded_path = urllib.parse.unquote(encoded_file_path)
    try:
        full_path = get_safe_path(decoded_path)
    except ValueError:
        return JSONResponse(status_code=403, content={"message": "Access denied"})

    return JSONResponse(status_code=200, content={
        "path": decoded_path,
        "exists": os.path.exists(full_path)
    })

@app.post("/mount/gcs", summary="Mount GCS bucket/path to sandbox", response_model=GCSMountResponse)
async def mount_gcs(request: GCSMountRequest):
    """
    Dynamically mount a GCS bucket/path to the sandbox.
    Supports one-time sync, continuous sync, and watch modes.
    """
    try:
        # Validate mount path is within /app
        mount_full_path = get_safe_path(request.mount_path)
        
        # Perform the sync
        result = await sync_gcs_folder(
            gcs_path=request.gcs_path,
            mount_path=mount_full_path,
            project_id=request.project_id
        )
        
        if not result["success"]:
            raise HTTPException(status_code=500, detail=result["message"])
        
        return GCSMountResponse(
            success=True,
            message=result["message"],
            files_synced=result["files_synced"],
            mount_path=request.mount_path
        )
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Mount operation failed: {str(e)}")

@app.get("/mount/gcs/{mount_path:path}", summary="List mounted GCS files")
async def list_mounted_gcs_files(mount_path: str):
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
