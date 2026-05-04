#!/usr/bin/env python3
"""
Enhanced GCS Helper with comprehensive operations: pull, push, sync, list, diff.
Provides high-level interface for GCS operations through sandbox runtime.
"""

import requests
import json
import time
from typing import Optional, List, Dict, Any
from dataclasses import dataclass

@dataclass
class GCSOperationResult:
    """Result of a GCS operation."""
    success: bool
    message: str
    data: Dict[str, Any] = None

class EnhancedGCSHelper:
    """Enhanced GCS helper with comprehensive operations."""
    
    def __init__(self, sandbox, project_id: Optional[str] = None):
        """
        Initialize GCS helper.
        
        Args:
            sandbox: SandboxClient instance for executing commands
            project_id: GCP project ID (optional)
        """
        self.sandbox = sandbox
        self.project_id = project_id
    
    def pull_from_gcs(self, gcs_path: str, local_path: str) -> GCSOperationResult:
        """
        Pull files from GCS to local directory.
        
        Args:
            gcs_path: GCS path in format "gs://bucket/path"
            local_path: Local directory path
            
        Returns:
            GCSOperationResult with pull details
        """
        try:
            # Build command for GCS pull script
            cmd = [
                "python3", "/app/scripts/gcs_pull.py",
                "--gcs-path", gcs_path,
                "--local-path", local_path
            ]
            
            if self.project_id:
                cmd.extend(["--project-id", self.project_id])
            
            # Execute command in sandbox
            result = self.sandbox.commands.run(" ".join(cmd))
            
            if result.exit_code == 0:
                # Parse JSON output from script
                import json
                script_result = json.loads(result.stdout)
                return GCSOperationResult(
                    success=script_result["success"],
                    message=script_result["message"],
                    data=script_result
                )
            else:
                return GCSOperationResult(
                    success=False,
                    message=f"Pull failed: {result.stderr}"
                )
                
        except Exception as e:
            return GCSOperationResult(
                success=False,
                message=f"Pull failed: {str(e)}"
            )
    
    def push_to_gcs(self, gcs_path: str, local_path: str, 
                   version_strategy: str = "timestamp") -> GCSOperationResult:
        """
        Push files from local directory to GCS.
        
        Args:
            gcs_path: GCS path in format "gs://bucket/path"
            local_path: Local directory path
            version_strategy: Versioning strategy ("timestamp" or "directory")
            
        Returns:
            GCSOperationResult with push details
        """
        try:
            # Build command for GCS push script
            cmd = [
                "python3", "/app/scripts/gcs_push.py",
                "--gcs-path", gcs_path,
                "--local-path", local_path,
                "--version-strategy", version_strategy
            ]
            
            if self.project_id:
                cmd.extend(["--project-id", self.project_id])
            
            # Execute command in sandbox
            result = self.sandbox.commands.run(" ".join(cmd))
            
            if result.exit_code == 0:
                # Parse JSON output from script
                import json
                script_result = json.loads(result.stdout)
                return GCSOperationResult(
                    success=script_result["success"],
                    message=script_result["message"],
                    data=script_result
                )
            else:
                return GCSOperationResult(
                    success=False,
                    message=f"Push failed: {result.stderr}"
                )
                
        except Exception as e:
            return GCSOperationResult(
                success=False,
                message=f"Push error: {str(e)}"
            )
    
    def sync_gcs(self, gcs_path: str, local_path: str, 
                direction: str = "both") -> GCSOperationResult:
        """
        Sync files between local directory and GCS.
        
        Args:
            gcs_path: GCS path in format "gs://bucket/path"
            local_path: Local directory path
            direction: Sync direction ("pull", "push", "both")
            
        Returns:
            GCSOperationResult with sync details
        """
        try:
            # Build command for GCS sync script
            cmd = [
                "python3", "/app/scripts/gcs_sync.py",
                "--gcs-path", gcs_path,
                "--local-path", local_path,
                "--direction", direction
            ]
            
            if self.project_id:
                cmd.extend(["--project-id", self.project_id])
            
            # Execute command in sandbox
            result = self.sandbox.commands.run(" ".join(cmd))
            
            if result.exit_code == 0:
                # Parse JSON output from script
                import json
                script_result = json.loads(result.stdout)
                return GCSOperationResult(
                    success=script_result["success"],
                    message=script_result["message"],
                    data=script_result
                )
            else:
                return GCSOperationResult(
                    success=False,
                    message=f"Sync failed: {result.stderr}"
                )
                
        except Exception as e:
            return GCSOperationResult(
                success=False,
                message=f"Sync error: {str(e)}"
            )
    
    def list_gcs_files(self, gcs_path: str, recursive: bool = True) -> GCSOperationResult:
        """
        List files in GCS path.
        
        Args:
            gcs_path: GCS path in format "gs://bucket/path"
            recursive: Whether to list files recursively
            
        Returns:
            GCSOperationResult with file list
        """
        try:
            # Build command for GCS list script
            cmd = [
                "python3", "/app/scripts/gcs_list.py",
                "--gcs-path", gcs_path
            ]
            
            if recursive:
                cmd.append("--recursive")
            else:
                cmd.append("--no-recursive")
            
            if self.project_id:
                cmd.extend(["--project-id", self.project_id])
            
            # Execute command in sandbox
            result = self.sandbox.commands.run(" ".join(cmd))
            
            if result.exit_code == 0:
                # Parse JSON output from script
                import json
                script_result = json.loads(result.stdout)
                return GCSOperationResult(
                    success=script_result["success"],
                    message=f"Listed {script_result.get('count', 0)} files",
                    data=script_result
                )
            else:
                return GCSOperationResult(
                    success=False,
                    message=f"List failed: {result.stderr}"
                )
                
        except Exception as e:
            return GCSOperationResult(
                success=False,
                message=f"List error: {str(e)}"
            )
    
    def diff_gcs_local(self, gcs_path: str, local_path: str) -> GCSOperationResult:
        """
        Compare local files with GCS files.
        
        Args:
            gcs_path: GCS path in format "gs://bucket/path"
            local_path: Local directory path
            
        Returns:
            GCSOperationResult with differences
        """
        try:
            # Build command for GCS diff script
            cmd = [
                "python3", "/app/scripts/gcs_diff.py",
                "--gcs-path", gcs_path,
                "--local-path", local_path
            ]
            
            if self.project_id:
                cmd.extend(["--project-id", self.project_id])
            
            # Execute command in sandbox
            result = self.sandbox.commands.run(" ".join(cmd))
            
            if result.exit_code == 0:
                # Parse JSON output from script
                import json
                script_result = json.loads(result.stdout)
                return GCSOperationResult(
                    success=script_result["success"],
                    message=f"Found {script_result.get('differences_count', 0)} differences",
                    data=script_result
                )
            else:
                return GCSOperationResult(
                    success=False,
                    message=f"Diff failed: {result.stderr}"
                )
                
        except Exception as e:
            return GCSOperationResult(
                success=False,
                message=f"Diff error: {str(e)}"
            )
    
    def init_sync_state(self, local_path: str, gcs_path: str) -> GCSOperationResult:
        """
        Initialize sync state for tracking changes.
        
        Args:
            local_path: Local directory path
            gcs_path: GCS path in format "gs://bucket/path"
            
        Returns:
            GCSOperationResult with sync state details
        """
        try:
            params = {
                "local_path": local_path,
                "gcs_path": gcs_path
            }
            
            response = requests.post(f"{self.base_url}/gcs/sync-state", params=params)
            
            if response.status_code == 200:
                result = response.json()
                return GCSOperationResult(
                    success=True,
                    message=result["message"],
                    data=result
                )
            else:
                return GCSOperationResult(
                    success=False,
                    message=f"Init sync state failed: {response.text}"
                )
                
        except Exception as e:
            return GCSOperationResult(
                success=False,
                message=f"Init sync state error: {str(e)}"
            )
    
    def clear_sync_state(self, local_path: str, gcs_path: str) -> GCSOperationResult:
        """
        Clear sync state for tracking changes.
        
        Args:
            local_path: Local directory path
            gcs_path: GCS path in format "gs://bucket/path"
            
        Returns:
            GCSOperationResult with clear result
        """
        try:
            params = {
                "local_path": local_path,
                "gcs_path": gcs_path
            }
            
            response = requests.delete(f"{self.base_url}/gcs/sync-state", params=params)
            
            if response.status_code == 200:
                result = response.json()
                return GCSOperationResult(
                    success=True,
                    message=result["message"],
                    data=result
                )
            else:
                return GCSOperationResult(
                    success=False,
                    message=f"Clear sync state failed: {response.text}"
                )
                
        except Exception as e:
            return GCSOperationResult(
                success=False,
                message=f"Clear sync state error: {str(e)}"
            )
    
    def execute_command(self, command: str) -> GCSOperationResult:
        """
        Execute a command in the sandbox.
        
        Args:
            command: Shell command to execute
            
        Returns:
            GCSOperationResult with command output
        """
        try:
            # Execute command directly using sandbox client
            result = self.sandbox.commands.run(command)
            
            return GCSOperationResult(
                success=result.exit_code == 0,
                message=f"Command executed with exit code {result.exit_code}",
                data={
                    "exit_code": result.exit_code,
                    "stdout": result.stdout,
                    "stderr": result.stderr
                }
            )
                
        except Exception as e:
            return GCSOperationResult(
                success=False,
                message=f"Command execution error: {str(e)}"
            )
    
    def wait_for_ready(self, timeout: int = 60) -> bool:
        """
        Wait for sandbox to be ready.
        
        Args:
            timeout: Maximum time to wait in seconds
            
        Returns:
            True if ready, False if timeout
        """
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            try:
                # Check sandbox status
                status, message = self.sandbox.status()
                if status == "SandboxReady":
                    return True
            except:
                pass
            time.sleep(2)
        
        return False

# Convenience functions for direct usage
def create_gcs_helper(sandbox, project_id: Optional[str] = None) -> EnhancedGCSHelper:
    """Create an enhanced GCS helper instance."""
    return EnhancedGCSHelper(sandbox, project_id)

def pull_files(sandbox, gcs_path: str, local_path: str, 
               project_id: Optional[str] = None) -> GCSOperationResult:
    """Convenience function for pulling files."""
    helper = EnhancedGCSHelper(sandbox, project_id)
    return helper.pull_from_gcs(gcs_path, local_path)

def push_files(sandbox, gcs_path: str, local_path: str,
               project_id: Optional[str] = None, version_strategy: str = "timestamp") -> GCSOperationResult:
    """Convenience function for pushing files."""
    helper = EnhancedGCSHelper(sandbox, project_id)
    return helper.push_to_gcs(gcs_path, local_path, version_strategy)

def sync_files(sandbox, gcs_path: str, local_path: str,
               project_id: Optional[str] = None, direction: str = "both") -> GCSOperationResult:
    """Convenience function for syncing files."""
    helper = EnhancedGCSHelper(sandbox, project_id)
    return helper.sync_gcs(gcs_path, local_path, direction)

def list_files(sandbox, gcs_path: str, 
               project_id: Optional[str] = None, recursive: bool = True) -> GCSOperationResult:
    """Convenience function for listing files."""
    helper = EnhancedGCSHelper(sandbox, project_id)
    return helper.list_gcs_files(gcs_path, recursive)

def diff_files(sandbox, gcs_path: str, local_path: str,
               project_id: Optional[str] = None) -> GCSOperationResult:
    """Convenience function for diffing files."""
    helper = EnhancedGCSHelper(sandbox, project_id)
    return helper.diff_gcs_local(gcs_path, local_path)
