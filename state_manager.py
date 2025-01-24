"""
State Management and Rollback System
Tracks provisioning state and enables rollback on failure
"""

import json
import shutil
from pathlib import Path
from typing import Dict, List, Optional, Any
from datetime import datetime
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class StateType(Enum):
    """Types of state snapshots"""
    PRE_INSTALL = "pre_install"
    POST_DEPENDENCIES = "post_dependencies"
    POST_CLONE = "post_clone"
    POST_BUILD = "post_build"
    POST_CONFIG = "post_config"


class StateManager:
    """Manages provisioning state and rollback"""
    
    def __init__(self, state_dir: str = ".provisioning_state"):
        """
        Initialize StateManager
        
        Args:
            state_dir: Directory to store state files
        """
        self.state_dir = Path(state_dir)
        self.state_dir.mkdir(exist_ok=True)
        self.snapshots: Dict[str, Dict[str, Any]] = {}
        self.rollback_stack: List[str] = []
    
    def create_snapshot(self, snapshot_id: str, state_type: StateType, 
                       metadata: Optional[Dict[str, Any]] = None) -> bool:
        """
        Create a state snapshot
        
        Args:
            snapshot_id: Unique identifier for snapshot
            state_type: Type of state
            metadata: Additional metadata to store
            
        Returns:
            True if snapshot created successfully
        """
        try:
            snapshot = {
                'snapshot_id': snapshot_id,
                'state_type': state_type.value,
                'timestamp': datetime.now().isoformat(),
                'metadata': metadata or {}
            }
            
            snapshot_file = self.state_dir / f"{snapshot_id}.json"
            with open(snapshot_file, 'w') as f:
                json.dump(snapshot, f, indent=2)
            
            self.snapshots[snapshot_id] = snapshot
            self.rollback_stack.append(snapshot_id)
            
            logger.info(f"Created snapshot: {snapshot_id} ({state_type.value})")
            return True
            
        except Exception as e:
            logger.error(f"Failed to create snapshot: {e}")
            return False
    
    def get_snapshot(self, snapshot_id: str) -> Optional[Dict[str, Any]]:
        """Get a snapshot by ID"""
        return self.snapshots.get(snapshot_id)
    
    def list_snapshots(self) -> List[str]:
        """List all snapshot IDs"""
        return list(self.snapshots.keys())
    
    def rollback_to_snapshot(self, snapshot_id: str, ssh_client) -> bool:
        """
        Rollback to a specific snapshot
        
        Args:
            snapshot_id: Snapshot to rollback to
            ssh_client: SSH client for remote operations
            
        Returns:
            True if rollback successful
        """
        snapshot = self.get_snapshot(snapshot_id)
        if not snapshot:
            logger.error(f"Snapshot not found: {snapshot_id}")
            return False
        
        logger.info(f"Rolling back to snapshot: {snapshot_id}")
        
        # Get all snapshots after this one
        current_index = self.rollback_stack.index(snapshot_id) if snapshot_id in self.rollback_stack else -1
        snapshots_to_rollback = self.rollback_stack[current_index + 1:]
        
        # Rollback in reverse order
        for snap_id in reversed(snapshots_to_rollback):
            if not self._rollback_single_snapshot(snap_id, ssh_client):
                logger.warning(f"Failed to rollback snapshot: {snap_id}")
        
        # Update rollback stack
        self.rollback_stack = self.rollback_stack[:current_index + 1]
        
        logger.info("Rollback completed")
        return True
    
    def _rollback_single_snapshot(self, snapshot_id: str, ssh_client) -> bool:
        """Rollback a single snapshot"""
        snapshot = self.get_snapshot(snapshot_id)
        if not snapshot:
            return False
        
        state_type = snapshot.get('state_type')
        metadata = snapshot.get('metadata', {})
        
        try:
            if state_type == StateType.POST_DEPENDENCIES.value:
                # Rollback: Remove installed packages (if possible)
                logger.info("Rolling back dependency installation...")
                # Note: Full rollback of apt packages is complex, this is simplified
                
            elif state_type == StateType.POST_CLONE.value:
                # Rollback: Remove cloned packages
                workspace = metadata.get('workspace_path', '~/ros2_ws')
                packages = metadata.get('cloned_packages', [])
                for package in packages:
                    cmd = f"rm -rf {workspace}/src/{package}"
                    stdin, stdout, stderr = ssh_client.exec_command(cmd)
                    exit_code = stdout.channel.recv_exit_status()
                    if exit_code == 0:
                        logger.info(f"Removed package: {package}")
                
            elif state_type == StateType.POST_BUILD.value:
                # Rollback: Remove build artifacts
                workspace = metadata.get('workspace_path', '~/ros2_ws')
                cmd = f"rm -rf {workspace}/build {workspace}/install {workspace}/log"
                stdin, stdout, stderr = ssh_client.exec_command(cmd)
                exit_code = stdout.channel.recv_exit_status()
                if exit_code == 0:
                    logger.info("Removed build artifacts")
                
            elif state_type == StateType.POST_CONFIG.value:
                # Rollback: Remove configuration files
                config_files = metadata.get('config_files', [])
                for config_file in config_files:
                    cmd = f"rm -f {config_file}"
                    stdin, stdout, stderr = ssh_client.exec_command(cmd)
                    exit_code = stdout.channel.recv_exit_status()
                    if exit_code == 0:
                        logger.info(f"Removed config: {config_file}")
            
            return True
            
        except Exception as e:
            logger.error(f"Error during rollback: {e}")
            return False
    
    def rollback_latest(self, ssh_client) -> bool:
        """Rollback to the previous snapshot"""
        if len(self.rollback_stack) < 2:
            logger.warning("No previous snapshot to rollback to")
            return False
        
        previous_snapshot = self.rollback_stack[-2]
        return self.rollback_to_snapshot(previous_snapshot, ssh_client)
    
    def cleanup(self, keep_latest: bool = True):
        """Clean up old snapshots"""
        if keep_latest and self.rollback_stack:
            latest = self.rollback_stack[-1]
            snapshots_to_keep = {latest}
        else:
            snapshots_to_keep = set()
        
        for snapshot_file in self.state_dir.glob("*.json"):
            snapshot_id = snapshot_file.stem
            if snapshot_id not in snapshots_to_keep:
                snapshot_file.unlink()
                if snapshot_id in self.snapshots:
                    del self.snapshots[snapshot_id]
        
        logger.info("Cleaned up old snapshots")
    
    def save_state(self, file_path: str):
        """Save state to file"""
        state_data = {
            'snapshots': self.snapshots,
            'rollback_stack': self.rollback_stack
        }
        
        with open(file_path, 'w') as f:
            json.dump(state_data, f, indent=2)
    
    def load_state(self, file_path: str):
        """Load state from file"""
        with open(file_path, 'r') as f:
            state_data = json.load(f)
        
        self.snapshots = state_data.get('snapshots', {})
        self.rollback_stack = state_data.get('rollback_stack', [])

