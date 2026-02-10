"""Helm service for managing store deployments via subprocess."""
import subprocess
import logging
import json
from typing import Optional, Dict, Any
from pathlib import Path

logger = logging.getLogger(__name__)


class HelmCommandError(Exception):
    """Raised when a Helm command fails."""
    pass


class HelmService:
    """Manages Helm CLI commands for store provisioning."""
    
    def __init__(
        self,
        helm_binary: str = "helm",
        chart_path: str = "../charts/store",
        timeout: int = 60,
    ):
        """
        Initialize Helm service.
        
        Args:
            helm_binary: Path to helm executable
            chart_path: Path to the store chart (relative to API working dir)
            timeout: Command timeout in seconds
        """
        self.helm_binary = helm_binary
        self.chart_path = chart_path
        self.timeout = timeout
    
    def _run_command(self, cmd: list) -> str:
        """
        Run a shell command safely.
        
        Args:
            cmd: Command as list (for subprocess safety)
            
        Returns:
            stdout output
            
        Raises:
            HelmCommandError: If command fails
        """
        logger.debug(f"Running: {' '.join(cmd)}")
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=self.timeout,
                check=False,  # Don't raise on non-zero exit; we handle it
            )
            
            if result.returncode != 0:
                error_msg = result.stderr or result.stdout
                logger.error(f"Command failed: {' '.join(cmd)}\n{error_msg}")
                raise HelmCommandError(error_msg)
            
            return result.stdout
        except subprocess.TimeoutExpired as e:
            logger.error(f"Command timeout after {self.timeout}s: {' '.join(cmd)}")
            raise HelmCommandError(f"Command timeout: {e}") from e
        except FileNotFoundError:
            logger.error(f"Helm binary not found: {self.helm_binary}")
            raise HelmCommandError(f"Helm binary not found: {self.helm_binary}") from None
    
    def helm_repo_update(self) -> None:
        """Update Helm repositories."""
        cmd = [self.helm_binary, "repo", "update"]
        try:
            self._run_command(cmd)
        except HelmCommandError as e:
            logger.warning(f"Repo update failed (non-critical): {e}")
    
    def helm_install_or_upgrade(
        self,
        release_name: str,
        namespace: str,
        values_file: str,
        sets: Optional[Dict[str, str]] = None,
    ) -> None:
        """
        Install or upgrade a Helm release (idempotent).
        
        This uses --dry-run=client first to validate, then applies.
        
        Args:
            release_name: Helm release name
            namespace: Kubernetes namespace
            values_file: Path to values YAML file
            sets: Additional --set parameters
            
        Raises:
            HelmCommandError: If install/upgrade fails
        """
        # Ensure namespace exists
        self._ensure_namespace(namespace)
        
        # Build command
        cmd = [
            self.helm_binary,
            "upgrade",
            "--install",  # Install if not exists, upgrade if exists (idempotent)
            release_name,
            self.chart_path,
            "-n", namespace,
            "-f", values_file,
        ]
        
        # Add --set parameters
        if sets:
            for key, value in sets.items():
                cmd.extend(["--set", f"{key}={value}"])
        
        # Validate with dry-run first
        dry_run_cmd = cmd + ["--dry-run=client"]
        logger.info(f"Validating Helm chart (dry-run) for {release_name}...")
        try:
            self._run_command(dry_run_cmd)
        except HelmCommandError as e:
            logger.error(f"Helm validation failed: {e}")
            raise
        
        # Apply for real
        logger.info(f"Installing/upgrading Helm release {release_name}...")
        self._run_command(cmd)
        logger.info(f"Successfully deployed {release_name} to {namespace}")
    
    def helm_uninstall(self, release_name: str, namespace: str) -> None:
        """
        Uninstall a Helm release.
        
        Args:
            release_name: Helm release name
            namespace: Kubernetes namespace
        """
        cmd = [
            self.helm_binary,
            "uninstall",
            release_name,
            "-n", namespace,
        ]
        
        logger.info(f"Uninstalling Helm release {release_name}...")
        try:
            self._run_command(cmd)
            logger.info(f"Successfully uninstalled {release_name}")
        except HelmCommandError as e:
            # Don't fail if release doesn't exist
            if "release not found" in str(e).lower():
                logger.info(f"Release {release_name} not found (already deleted)")
            else:
                raise
    
    def helm_list(self, namespace: str) -> list:
        """
        List Helm releases in a namespace.
        
        Args:
            namespace: Kubernetes namespace
            
        Returns:
            List of releases
        """
        cmd = [
            self.helm_binary,
            "list",
            "-n", namespace,
            "-o", "json",
        ]
        
        try:
            output = self._run_command(cmd)
            return json.loads(output) if output.strip() else []
        except (HelmCommandError, json.JSONDecodeError) as e:
            logger.warning(f"Failed to list releases in {namespace}: {e}")
            return []
    
    def _ensure_namespace(self, namespace: str) -> None:
        """
        Ensure Kubernetes namespace exists using kubectl.
        
        Args:
            namespace: Kubernetes namespace name
        """
        cmd = ["kubectl", "create", "namespace", namespace]
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            # Ignore if namespace already exists
            if result.returncode == 0 or "already exists" in result.stderr:
                logger.debug(f"Namespace {namespace} ready")
            else:
                raise HelmCommandError(result.stderr or result.stdout)
        except Exception as e:
            logger.warning(f"Failed to ensure namespace {namespace}: {e}")
            # Don't fail - namespace might already exist or be auto-created
