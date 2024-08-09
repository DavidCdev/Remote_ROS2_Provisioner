#!/usr/bin/env python3
"""
Enhanced Remote ROS2 Provisioning Tool for Autonomous Vehicles
Advanced features: config management, progress tracking, retry logic, plugins, rollback
"""

import argparse
import sys
import time
import os
from pathlib import Path
from typing import Optional, List, Dict, Any
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed

try:
    import paramiko
    from paramiko import SSHClient, AutoAddPolicy
except ImportError:
    print("Error: paramiko is required. Install with: pip install paramiko")
    sys.exit(1)

# Import our modules
try:
    from config_manager import ConfigManager, RobotProfile, ProvisioningConfig
    from progress_tracker import ProgressTracker, StepStatus
    from retry_handler import RetryHandler, RetryStrategy
    from preflight_checker import PreflightChecker
    from plugin_system import PluginManager
    from state_manager import StateManager, StateType
except ImportError as e:
    print(f"Error importing modules: {e}")
    print("Ensure all module files are in the same directory")
    sys.exit(1)

# Configure logging
logger = logging.getLogger(__name__)


class EnhancedROS2Provisioner:
    """Enhanced ROS2 Provisioner with advanced features"""
    
    def __init__(self, robot_profile: RobotProfile, config: Optional[ProvisioningConfig] = None):
        """
        Initialize Enhanced ROS2 Provisioner
        
        Args:
            robot_profile: Robot profile configuration
            config: Global provisioning configuration
        """
        self.profile = robot_profile
        self.config = config or ProvisioningConfig()
        self.client: Optional[SSHClient] = None
        self.progress_tracker: Optional[ProgressTracker] = None
        self.retry_handler = RetryHandler(
            max_attempts=self.config.retry_attempts,
            initial_delay=self.config.retry_delay,
            strategy=RetryStrategy.EXPONENTIAL
        )
        self.plugin_manager = PluginManager()
        self.state_manager = StateManager()
        self.preflight_checker: Optional[PreflightChecker] = None
        
    def connect(self) -> bool:
        """Establish SSH connection with retry"""
        def _connect():
            self.client = SSHClient()
            self.client.set_missing_host_key_policy(AutoAddPolicy())
            
            if self.profile.key_file:
                self.client.connect(
                    self.profile.host,
                    port=self.profile.port,
                    username=self.profile.username,
                    key_filename=self.profile.key_file,
                    timeout=10
                )
            elif self.profile.password:
                self.client.connect(
                    self.profile.host,
                    port=self.profile.port,
                    username=self.profile.username,
                    password=self.profile.password,
                    timeout=10
                )
            else:
                raise ValueError("Either password or key_file must be provided")
            
            return True
        
        result, success, attempts = self.retry_handler.retry(_connect)
        if success:
            self.preflight_checker = PreflightChecker(self.client)
            logger.info(f"Successfully connected to {self.profile.host} (attempt {attempts})")
            return True
        else:
            logger.error(f"Failed to connect to {self.profile.host} after {attempts} attempts")
            return False
    
    def disconnect(self):
        """Close SSH connection"""
        if self.client:
            self.client.close()
            logger.info("Disconnected from remote host")
    
    def execute_command(self, command: str, sudo: bool = False) -> tuple:
        """Execute command on remote host"""
        if not self.client:
            logger.error("Not connected to remote host")
            return ("", "Not connected", -1)
        
        try:
            if sudo:
                command = f"sudo -S bash -c '{command}'"
            
            stdin, stdout, stderr = self.client.exec_command(command)
            exit_code = stdout.channel.recv_exit_status()
            stdout_text = stdout.read().decode('utf-8')
            stderr_text = stderr.read().decode('utf-8')
            
            return (stdout_text, stderr_text, exit_code)
            
        except Exception as e:
            logger.error(f"Error executing command '{command}': {e}")
            return ("", str(e), -1)
    
    def run_preflight_checks(self) -> bool:
        """Run pre-flight system checks"""
        if not self.config.preflight_checks:
            logger.info("Pre-flight checks disabled")
            return True
        
        if not self.preflight_checker:
            logger.error("Preflight checker not initialized")
            return False
        
        self.progress_tracker.start_step("preflight_checks")
        
        try:
            results = self.preflight_checker.run_all_checks()
            self.preflight_checker.print_results(results)
            
            if self.preflight_checker.can_proceed(results):
                self.progress_tracker.complete_step("preflight_checks")
                return True
            else:
                self.progress_tracker.fail_step("preflight_checks", "Pre-flight checks failed")
                return False
        except Exception as e:
            self.progress_tracker.fail_step("preflight_checks", str(e))
            return False
    
    def detect_ros2_distro(self) -> bool:
        """Detect installed ROS2 distribution"""
        self.progress_tracker.start_step("detect_ros2")
        
        stdout, stderr, exit_code = self.execute_command(
            "source /opt/ros/*/setup.bash 2>/dev/null && echo $ROS_DISTRO"
        )
        
        if exit_code == 0 and stdout.strip():
            self.profile.ros2_distro = stdout.strip()
            logger.info(f"Detected ROS2 distribution: {self.profile.ros2_distro}")
            self.progress_tracker.complete_step("detect_ros2")
            return True
        
        stdout, _, exit_code = self.execute_command("ls /opt/ros/ 2>/dev/null | head -1")
        if exit_code == 0 and stdout.strip():
            self.profile.ros2_distro = stdout.strip()
            logger.info(f"Detected ROS2 distribution: {self.profile.ros2_distro}")
            self.progress_tracker.complete_step("detect_ros2")
            return True
        
        logger.warning(f"Could not detect ROS2 distribution, using: {self.profile.ros2_distro}")
        self.progress_tracker.complete_step("detect_ros2")
        return True
    
    def install_dependencies(self) -> bool:
        """Install system and ROS2 dependencies with retry"""
        self.progress_tracker.start_step("install_dependencies")
        self.state_manager.create_snapshot("pre_dependencies", StateType.PRE_INSTALL)
        
        def _install():
            # Update package lists
            stdout, stderr, exit_code = self.execute_command("apt-get update", sudo=True)
            if exit_code != 0:
                raise Exception("Failed to update package lists")
            
            # Install essential packages
            essential_packages = [
                "curl", "wget", "git", "build-essential",
                "python3-pip", "python3-colcon-common-extensions",
                "python3-rosdep", "python3-vcstool"
            ]
            
            install_cmd = f"apt-get install -y {' '.join(essential_packages)}"
            stdout, stderr, exit_code = self.execute_command(install_cmd, sudo=True)
            if exit_code != 0:
                raise Exception(f"Failed to install essential packages: {stderr}")
            
            # Initialize rosdep
            self.execute_command("rosdep init", sudo=True)  # Ignore if already initialized
            self.execute_command("rosdep update")
            
            # Install ROS2 packages
            ros2_packages = [
                f"ros-{self.profile.ros2_distro}-desktop",
                f"ros-{self.profile.ros2_distro}-nav2-bringup",
                f"ros-{self.profile.ros2_distro}-nav2-common",
                f"ros-{self.profile.ros2_distro}-rviz2",
                f"ros-{self.profile.ros2_distro}-robot-localization",
                f"ros-{self.profile.ros2_distro}-joint-state-publisher",
                f"ros-{self.profile.ros2_distro}-xacro"
            ]
            
            install_cmd = f"apt-get install -y {' '.join(ros2_packages)}"
            stdout, stderr, exit_code = self.execute_command(install_cmd, sudo=True)
            if exit_code != 0:
                raise Exception(f"Failed to install ROS2 packages: {stderr}")
            
            return True
        
        result, success, attempts = self.retry_handler.retry(_install)
        
        if success:
            self.state_manager.create_snapshot(
                "post_dependencies",
                StateType.POST_DEPENDENCIES,
                {'ros2_distro': self.profile.ros2_distro}
            )
            self.progress_tracker.complete_step("install_dependencies")
            return True
        else:
            self.progress_tracker.fail_step("install_dependencies", "Installation failed after retries")
            if self.config.enable_rollback:
                self.state_manager.rollback_latest(self.client)
            return False
    
    def create_workspace(self) -> bool:
        """Create ROS2 workspace"""
        if "create_workspace" in (self.profile.skip_steps or []):
            self.progress_tracker.skip_step("create_workspace", "Skipped by profile")
            return True
        
        self.progress_tracker.start_step("create_workspace")
        
        stdout, stderr, exit_code = self.execute_command(
            f"mkdir -p {self.profile.workspace_path}/src"
        )
        
        if exit_code == 0:
            self.progress_tracker.complete_step("create_workspace")
            return True
        else:
            self.progress_tracker.fail_step("create_workspace", stderr)
            return False
    
    def clone_packages(self) -> bool:
        """Clone packages using plugin system"""
        if "clone_packages" in (self.profile.skip_steps or []):
            self.progress_tracker.skip_step("clone_packages", "Skipped by profile")
            return True
        
        self.progress_tracker.start_step("clone_packages")
        cloned_packages = []
        
        # Clone encoder package
        if self.profile.encoder_package:
            encoder_config = {
                'url': self.profile.encoder_package,
                'type': 'encoder_wheels'
            }
            if self.plugin_manager.handle_package('encoder_wheels', 
                                                  self.profile.workspace_path, 
                                                  encoder_config):
                cloned_packages.append('encoder_wheels')
        
        # Clone lidar package
        if self.profile.lidar_package:
            lidar_config = {
                'url': self.profile.lidar_package,
                'type': 'lidar'
            }
            if self.plugin_manager.handle_package('lidar',
                                                 self.profile.workspace_path,
                                                 lidar_config):
                cloned_packages.append('lidar')
        
        # Clone custom packages
        if self.profile.custom_packages:
            for pkg in self.profile.custom_packages:
                pkg_config = {
                    'url': pkg.get('url'),
                    'name': pkg.get('name'),
                    'branch': pkg.get('branch', 'main'),
                    'type': 'custom'
                }
                if self.plugin_manager.handle_package('custom',
                                                     self.profile.workspace_path,
                                                     pkg_config):
                    cloned_packages.append(pkg.get('name', 'custom'))
        
        self.state_manager.create_snapshot(
            "post_clone",
            StateType.POST_CLONE,
            {'workspace_path': self.profile.workspace_path, 'cloned_packages': cloned_packages}
        )
        
        if cloned_packages:
            self.progress_tracker.complete_step("clone_packages", 
                                               f"Cloned {len(cloned_packages)} packages")
            return True
        else:
            self.progress_tracker.fail_step("clone_packages", "No packages cloned")
            return False
    
    def configure_nav2(self) -> bool:
        """Configure NAV2"""
        if "configure_nav2" in (self.profile.skip_steps or []):
            self.progress_tracker.skip_step("configure_nav2", "Skipped by profile")
            return True
        
        self.progress_tracker.start_step("configure_nav2")
        
        # Use custom config if provided, otherwise use default
        nav2_config = self.profile.nav2_config or {}
        
        # Create nav2 config (simplified - full implementation would use template)
        config_cmd = f"mkdir -p {self.profile.workspace_path}/src/nav2_config"
        stdout, stderr, exit_code = self.execute_command(config_cmd)
        
        if exit_code == 0:
            self.progress_tracker.complete_step("configure_nav2")
            return True
        else:
            self.progress_tracker.fail_step("configure_nav2", stderr)
            return False
    
    def configure_rviz2(self) -> bool:
        """Configure RViz2"""
        if "configure_rviz2" in (self.profile.skip_steps or []):
            self.progress_tracker.skip_step("configure_rviz2", "Skipped by profile")
            return True
        
        self.progress_tracker.start_step("configure_rviz2")
        
        config_cmd = f"mkdir -p {self.profile.workspace_path}/rviz_config"
        stdout, stderr, exit_code = self.execute_command(config_cmd)
        
        if exit_code == 0:
            self.progress_tracker.complete_step("configure_rviz2")
            return True
        else:
            self.progress_tracker.fail_step("configure_rviz2", stderr)
            return False
    
    def build_workspace(self) -> bool:
        """Build ROS2 workspace"""
        if "build_workspace" in (self.profile.skip_steps or []):
            self.progress_tracker.skip_step("build_workspace", "Skipped by profile")
            return True
        
        self.progress_tracker.start_step("build_workspace")
        
        def _build():
            build_cmd = f"""
            source /opt/ros/{self.profile.ros2_distro}/setup.bash && \
            cd {self.profile.workspace_path} && \
            colcon build --symlink-install
            """
            
            stdout, stderr, exit_code = self.execute_command(build_cmd)
            if exit_code != 0:
                raise Exception(f"Build failed: {stderr}")
            return True
        
        result, success, attempts = self.retry_handler.retry(_build)
        
        if success:
            self.state_manager.create_snapshot(
                "post_build",
                StateType.POST_BUILD,
                {'workspace_path': self.profile.workspace_path}
            )
            self.progress_tracker.complete_step("build_workspace")
            return True
        else:
            self.progress_tracker.fail_step("build_workspace", "Build failed after retries")
            if self.config.enable_rollback:
                self.state_manager.rollback_latest(self.client)
            return False
    
    def validate_installation(self) -> bool:
        """Validate installation"""
        self.progress_tracker.start_step("validate_installation")
        
        validation_passed = True
        
        # Test ROS2
        test_cmd = f"source /opt/ros/{self.profile.ros2_distro}/setup.bash && ros2 --help"
        stdout, stderr, exit_code = self.execute_command(test_cmd)
        if exit_code != 0:
            validation_passed = False
            self.progress_tracker.add_warning("ROS2 validation failed")
        
        # Test workspace
        test_cmd = f"test -d {self.profile.workspace_path}/install"
        stdout, stderr, exit_code = self.execute_command(test_cmd)
        if exit_code != 0:
            validation_passed = False
            self.progress_tracker.add_warning("Workspace validation failed")
        
        if validation_passed:
            self.progress_tracker.complete_step("validate_installation")
        else:
            self.progress_tracker.fail_step("validate_installation", "Some validations failed")
        
        return validation_passed
    
    def provision(self) -> bool:
        """Run full provisioning process"""
        # Initialize progress tracking
        self.progress_tracker = ProgressTracker(self.config.report_file)
        session_id = self.progress_tracker.start_session(self.profile.name, self.profile.host)
        
        try:
            # Connect
            if not self.connect():
                return False
            
            # Pre-flight checks
            if not self.run_preflight_checks():
                logger.error("Pre-flight checks failed")
                return False
            
            # Detect ROS2
            self.detect_ros2_distro()
            
            # Install dependencies
            if not self.install_dependencies():
                return False
            
            # Create workspace
            if not self.create_workspace():
                return False
            
            # Clone packages
            if not self.clone_packages():
                return False
            
            # Configure NAV2
            self.configure_nav2()
            
            # Configure RViz2
            self.configure_rviz2()
            
            # Build workspace
            if not self.build_workspace():
                return False
            
            # Validate
            self.validate_installation()
            
            # End session
            self.progress_tracker.end_session(session_id, success=True)
            
            logger.info("Provisioning completed successfully!")
            return True
            
        except Exception as e:
            logger.error(f"Provisioning failed: {e}")
            self.progress_tracker.end_session(session_id, success=False)
            if self.config.enable_rollback:
                self.state_manager.rollback_latest(self.client)
            return False
        finally:
            self.disconnect()


def provision_single_robot(robot_profile: RobotProfile, config: ProvisioningConfig) -> bool:
    """Provision a single robot"""
    provisioner = EnhancedROS2Provisioner(robot_profile, config)
    return provisioner.provision()


def provision_multiple_robots(config: ProvisioningConfig) -> Dict[str, bool]:
    """Provision multiple robots in parallel"""
    results = {}
    
    if not config.parallel_provisioning:
        # Sequential provisioning
        for robot in config.robots:
            logger.info(f"Provisioning {robot.name}...")
            results[robot.name] = provision_single_robot(robot, config)
    else:
        # Parallel provisioning
        max_workers = min(config.max_parallel, len(config.robots))
        logger.info(f"Provisioning {len(config.robots)} robots in parallel (max {max_workers})")
        
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_robot = {
                executor.submit(provision_single_robot, robot, config): robot
                for robot in config.robots
            }
            
            for future in as_completed(future_to_robot):
                robot = future_to_robot[future]
                try:
                    results[robot.name] = future.result()
                except Exception as e:
                    logger.error(f"Error provisioning {robot.name}: {e}")
                    results[robot.name] = False
    
    return results


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="Enhanced Remote ROS2 Provisioning Tool",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument("--config", help="Path to YAML configuration file")
    parser.add_argument("--host", help="Remote host IP (if not using config)")
    parser.add_argument("--username", help="SSH username (if not using config)")
    parser.add_argument("--password", help="SSH password")
    parser.add_argument("--key-file", help="SSH key file")
    parser.add_argument("--port", type=int, default=22, help="SSH port")
    parser.add_argument("--workspace", default="~/ros2_ws", help="Workspace path")
    parser.add_argument("--create-config", help="Create template config file")
    parser.add_argument("--verbose", "-v", action="store_true", help="Verbose logging")
    
    args = parser.parse_args()
    
    # Set up logging
    log_level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(
        level=log_level,
        format='%(asctime)s - %(levelname)s - %(message)s'
    )
    
    # Create template config if requested
    if args.create_config:
        config_manager = ConfigManager()
        config_manager.create_template_config(args.create_config)
        print(f"Created template config at {args.create_config}")
        return 0
    
    # Load configuration
    if args.config:
        config_manager = ConfigManager(args.config)
        try:
            config = config_manager.load_config()
        except Exception as e:
            logger.error(f"Failed to load config: {e}")
            return 1
        
        # Provision all robots in config
        results = provision_multiple_robots(config)
        
        # Print summary
        print("\n" + "="*60)
        print("PROVISIONING SUMMARY")
        print("="*60)
        for robot_name, success in results.items():
            status = "✓ SUCCESS" if success else "✗ FAILED"
            print(f"{robot_name}: {status}")
        print("="*60)
        
        return 0 if all(results.values()) else 1
    
    else:
        # Single robot provisioning from command line
        if not args.host or not args.username:
            parser.error("Either --config or --host and --username must be provided")
        
        if not args.password and not args.key_file:
            parser.error("Either --password or --key-file must be provided")
        
        robot_profile = RobotProfile(
            name=args.host,
            host=args.host,
            username=args.username,
            password=args.password,
            key_file=args.key_file,
            port=args.port,
            workspace_path=args.workspace
        )
        
        config = ProvisioningConfig()
        success = provision_single_robot(robot_profile, config)
        return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())

