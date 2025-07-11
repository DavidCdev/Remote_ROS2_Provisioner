"""
Configuration Manager for ROS2 Provisioning Tool
Handles YAML configuration files, robot profiles, and settings
"""

import yaml
import json
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
import logging

logger = logging.getLogger(__name__)


@dataclass
class RobotProfile:
    """Robot profile configuration"""
    name: str
    host: str
    username: str
    password: Optional[str] = None
    key_file: Optional[str] = None
    port: int = 22
    ros2_distro: str = "humble"
    workspace_path: str = "~/ros2_ws"
    robot_type: str = "differential_drive"  # differential_drive, omnidirectional, ackermann
    encoder_package: Optional[str] = None
    lidar_package: Optional[str] = None
    nav2_config: Optional[Dict[str, Any]] = None
    custom_packages: Optional[List[Dict[str, str]]] = None
    skip_steps: Optional[List[str]] = None
    timeout: int = 300


@dataclass
class ProvisioningConfig:
    """Main provisioning configuration"""
    default_ros2_distro: str = "humble"
    default_workspace: str = "~/ros2_ws"
    retry_attempts: int = 3
    retry_delay: int = 5
    parallel_provisioning: bool = False
    max_parallel: int = 3
    log_level: str = "INFO"
    log_file: Optional[str] = None
    report_file: Optional[str] = None
    enable_rollback: bool = True
    preflight_checks: bool = True
    robots: List[RobotProfile] = None
    
    def __post_init__(self):
        if self.robots is None:
            self.robots = []


class ConfigManager:
    """Manages configuration loading and validation"""
    
    def __init__(self, config_path: Optional[str] = None):
        """
        Initialize ConfigManager
        
        Args:
            config_path: Path to YAML configuration file
        """
        self.config_path = config_path
        self.config: Optional[ProvisioningConfig] = None
        
    def load_config(self, config_path: Optional[str] = None) -> ProvisioningConfig:
        """
        Load configuration from YAML file
        
        Args:
            config_path: Path to config file (overrides instance config_path)
            
        Returns:
            ProvisioningConfig object
        """
        path = config_path or self.config_path
        if not path:
            logger.warning("No config path provided, using defaults")
            return ProvisioningConfig()
        
        config_file = Path(path)
        if not config_file.exists():
            logger.error(f"Config file not found: {path}")
            raise FileNotFoundError(f"Config file not found: {path}")
        
        try:
            with open(config_file, 'r') as f:
                data = yaml.safe_load(f)
            
            # Parse global settings
            global_settings = data.get('global', {})
            config = ProvisioningConfig(
                default_ros2_distro=global_settings.get('default_ros2_distro', 'humble'),
                default_workspace=global_settings.get('default_workspace', '~/ros2_ws'),
                retry_attempts=global_settings.get('retry_attempts', 3),
                retry_delay=global_settings.get('retry_delay', 5),
                parallel_provisioning=global_settings.get('parallel_provisioning', False),
                max_parallel=global_settings.get('max_parallel', 3),
                log_level=global_settings.get('log_level', 'INFO'),
                log_file=global_settings.get('log_file'),
                report_file=global_settings.get('report_file'),
                enable_rollback=global_settings.get('enable_rollback', True),
                preflight_checks=global_settings.get('preflight_checks', True)
            )
            
            # Parse robot profiles
            robots_data = data.get('robots', [])
            for robot_data in robots_data:
                robot = RobotProfile(
                    name=robot_data['name'],
                    host=robot_data['host'],
                    username=robot_data['username'],
                    password=robot_data.get('password'),
                    key_file=robot_data.get('key_file'),
                    port=robot_data.get('port', 22),
                    ros2_distro=robot_data.get('ros2_distro', config.default_ros2_distro),
                    workspace_path=robot_data.get('workspace_path', config.default_workspace),
                    robot_type=robot_data.get('robot_type', 'differential_drive'),
                    encoder_package=robot_data.get('encoder_package'),
                    lidar_package=robot_data.get('lidar_package'),
                    nav2_config=robot_data.get('nav2_config'),
                    custom_packages=robot_data.get('custom_packages'),
                    skip_steps=robot_data.get('skip_steps', []),
                    timeout=robot_data.get('timeout', 300)
                )
                config.robots.append(robot)
            
            self.config = config
            logger.info(f"Loaded configuration from {path}")
            return config
            
        except yaml.YAMLError as e:
            logger.error(f"Error parsing YAML config: {e}")
            raise
        except Exception as e:
            logger.error(f"Error loading config: {e}")
            raise
    
    def save_config(self, config: ProvisioningConfig, output_path: str):
        """
        Save configuration to YAML file
        
        Args:
            config: ProvisioningConfig to save
            output_path: Path to save config file
        """
        data = {
            'global': {
                'default_ros2_distro': config.default_ros2_distro,
                'default_workspace': config.default_workspace,
                'retry_attempts': config.retry_attempts,
                'retry_delay': config.retry_delay,
                'parallel_provisioning': config.parallel_provisioning,
                'max_parallel': config.max_parallel,
                'log_level': config.log_level,
                'log_file': config.log_file,
                'report_file': config.report_file,
                'enable_rollback': config.enable_rollback,
                'preflight_checks': config.preflight_checks
            },
            'robots': [asdict(robot) for robot in config.robots]
        }
        
        # Remove None values
        for robot in data['robots']:
            robot = {k: v for k, v in robot.items() if v is not None}
        
        with open(output_path, 'w') as f:
            yaml.dump(data, f, default_flow_style=False, sort_keys=False)
        
        logger.info(f"Saved configuration to {output_path}")
    
    def create_template_config(self, output_path: str):
        """Create a template configuration file"""
        template = {
            'global': {
                'default_ros2_distro': 'humble',
                'default_workspace': '~/ros2_ws',
                'retry_attempts': 3,
                'retry_delay': 5,
                'parallel_provisioning': False,
                'max_parallel': 3,
                'log_level': 'INFO',
                'log_file': 'provisioning.log',
                'report_file': 'provisioning_report.json',
                'enable_rollback': True,
                'preflight_checks': True
            },
            'robots': [
                {
                    'name': 'robot1',
                    'host': '192.168.1.100',
                    'username': 'robot',
                    'key_file': '~/.ssh/id_rsa',
                    'port': 22,
                    'ros2_distro': 'humble',
                    'workspace_path': '~/ros2_ws',
                    'robot_type': 'differential_drive',
                    'encoder_package': 'https://github.com/your-org/encoder-package.git',
                    'lidar_package': 'https://github.com/Slamtec/rplidar_ros2.git',
                    'skip_steps': [],
                    'timeout': 300,
                    'custom_packages': [
                        {
                            'name': 'custom_pkg',
                            'url': 'https://github.com/your-org/custom-pkg.git',
                            'branch': 'main'
                        }
                    ]
                }
            ]
        }
        
        with open(output_path, 'w') as f:
            yaml.dump(template, f, default_flow_style=False, sort_keys=False)
        
        logger.info(f"Created template config at {output_path}")

