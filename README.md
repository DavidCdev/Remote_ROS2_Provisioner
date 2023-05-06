# Remote ROS2 Provisioning Tool for Autonomous Vehicles

A comprehensive, enterprise-grade Python tool for remotely provisioning autonomous vehicles running ROS2. This advanced tool automates the complete setup process with sophisticated features including SSH connection management, dependency installation, code cloning, NAV2/RViz2 configuration, progress tracking, retry mechanisms, rollback capabilities, and multi-robot support.

## 🚀 Features

### Core Features
- **SSH Remote Connection**: Secure connection to remote vehicles using password or SSH key authentication
- **Automated Dependency Installation**: Installs ROS2, system packages, and required libraries
- **Code Cloning**: Automatically clones standard packages for encoder wheels and 2D lidar
- **NAV2 Configuration**: Sets up navigation stack with optimized parameters
- **RViz2 Configuration**: Creates visualization configuration for monitoring and debugging
- **Validation Testing**: Comprehensive tests to verify installation success
- **Workspace Management**: Creates and builds ROS2 workspace with all dependencies

### Advanced Features
- **📋 YAML Configuration**: Declarative configuration files for robot profiles and settings
- **📊 Progress Tracking**: Real-time progress tracking with detailed reporting
- **🔄 Retry Mechanisms**: Configurable retry logic with exponential backoff
- **🔌 Plugin System**: Extensible plugin architecture for custom package handlers
- **✅ Pre-flight Checks**: System validation before provisioning
- **⏪ Rollback Support**: State management with rollback capabilities
- **🤖 Multi-Robot Support**: Provision multiple robots sequentially or in parallel
- **📈 Reporting**: JSON reports with detailed session information
- **🔍 Enhanced Logging**: Comprehensive logging with file output

## 📋 Prerequisites

### Local Machine (where you run the tool)

- Python 3.8 or higher
- pip package manager
- SSH client installed

### Remote Vehicle (target machine)

- Ubuntu 20.04 (Focal) or Ubuntu 22.04 (Jammy) recommended
- SSH server running and accessible
- User with sudo privileges
- Internet connection for package downloads
- Minimum 10GB free disk space
- Minimum 2GB RAM

## 📦 Installation

1. **Clone or download this repository**

```bash
cd Remote_ROS2_Provisioner
```

2. **Install Python dependencies**

```bash
pip install -r requirements.txt
```

This installs:
- `paramiko` - SSH client library
- `PyYAML` - YAML configuration parsing

## 🎯 Quick Start

### Basic Usage (Command Line)

#### Using Password Authentication

```bash
python provision_ros2_enhanced.py --host <IP_ADDRESS> --username <USERNAME> --password <PASSWORD>
```

#### Using SSH Key Authentication (Recommended)

```bash
python provision_ros2_enhanced.py --host <IP_ADDRESS> --username <USERNAME> --key-file ~/.ssh/id_rsa
```

### Advanced Usage (Configuration File)

1. **Create a configuration file**

```bash
python provision_ros2_enhanced.py --create-config my_config.yaml
```

2. **Edit the configuration file** (see `example_config.yaml`)

3. **Run provisioning**

```bash
python provision_ros2_enhanced.py --config my_config.yaml
```

## 📖 Usage Guide

### Command Line Options

```bash
python provision_ros2_enhanced.py [OPTIONS]

Options:
  --config PATH          Path to YAML configuration file
  --host IP              Remote host IP address (if not using config)
  --username USER        SSH username (if not using config)
  --password PASS        SSH password
  --key-file PATH        Path to SSH private key file
  --port PORT            SSH port (default: 22)
  --workspace PATH       ROS2 workspace path (default: ~/ros2_ws)
  --create-config PATH   Create template configuration file
  --verbose, -v           Enable verbose logging
  --help, -h             Show help message
```

### Configuration File Format

See `example_config.yaml` for a complete example. Key sections:

#### Global Settings

```yaml
global:
  default_ros2_distro: "humble"
  default_workspace: "~/ros2_ws"
  retry_attempts: 3
  retry_delay: 5
  parallel_provisioning: false
  max_parallel: 3
  log_level: "INFO"
  log_file: "provisioning.log"
  report_file: "provisioning_report.json"
  enable_rollback: true
  preflight_checks: true
```

#### Robot Profiles

```yaml
robots:
  - name: "robot1"
    host: "192.168.1.100"
    username: "robot"
    key_file: "~/.ssh/id_rsa"
    ros2_distro: "humble"
    workspace_path: "~/ros2_ws"
    robot_type: "differential_drive"
    encoder_package: "https://github.com/your-org/encoder.git"
    lidar_package: "https://github.com/Slamtec/rplidar_ros2.git"
    custom_packages:
      - name: "custom_pkg"
        url: "https://github.com/your-org/custom.git"
        branch: "main"
    skip_steps: []
```

## 🔄 Installation Workflow

The enhanced provisioning tool follows this automated workflow:

### 1. **Configuration Loading**
   - Loads YAML configuration or uses CLI parameters
   - Validates configuration
   - Initializes components (progress tracker, retry handler, etc.)

### 2. **Connection Phase**
   - Establishes SSH connection with retry logic
   - Verifies connectivity and authentication
   - Creates progress tracking session

### 3. **Pre-flight Checks** (if enabled)
   - OS compatibility verification
   - Disk space validation (minimum 10GB)
   - Memory checks (minimum 2GB)
   - Sudo access verification
   - Internet connectivity test
   - Python version check
   - ROS2 installation detection

### 4. **Detection Phase**
   - Detects installed ROS2 distribution (Humble, Foxy, etc.)
   - Identifies system architecture and capabilities

### 5. **Dependency Installation** (with retry)
   - Updates package lists (`apt-get update`)
   - Installs essential system packages
   - Initializes and updates rosdep
   - Installs ROS2 packages (desktop, nav2, rviz2, etc.)
   - Creates state snapshot for rollback

### 6. **Workspace Setup**
   - Creates ROS2 workspace directory structure
   - Sets up `src/` directory for packages

### 7. **Code Cloning** (using plugin system)
   - Clones encoder wheels packages via plugin handler
   - Clones 2D lidar packages via plugin handler
   - Clones custom packages
   - Creates state snapshot

### 8. **Dependency Resolution**
   - Runs `rosdep install` on workspace packages
   - Installs package-specific dependencies

### 9. **NAV2 Configuration**
   - Creates `nav2_params.yaml` with optimized settings
   - Configures AMCL, navigation servers, controllers

### 10. **RViz2 Configuration**
   - Creates `default.rviz` configuration file
   - Pre-configured displays and tools

### 11. **Workspace Build** (with retry)
   - Sources ROS2 environment
   - Runs `colcon build --symlink-install`
   - Creates state snapshot

### 12. **Validation Testing**
   - Verifies ROS2 installation
   - Checks workspace build success
   - Validates NAV2/RViz2 packages
   - Confirms cloned packages

### 13. **Reporting**
   - Generates JSON report with session details
   - Saves progress tracking data
   - Outputs summary statistics

## 🏗️ Architecture

The tool uses a modular, plugin-based architecture:

- **Config Manager**: YAML configuration parsing and management
- **Progress Tracker**: Real-time progress tracking and reporting
- **Retry Handler**: Configurable retry logic with multiple strategies
- **Preflight Checker**: System validation before provisioning
- **Plugin System**: Extensible package handler architecture
- **State Manager**: State snapshots and rollback capabilities
- **Enhanced Provisioner**: Main orchestrator integrating all components

See `ARCHITECTURE.md` for detailed architecture documentation.

## 🔌 Plugin System

### Creating Custom Package Handlers

1. Create a class inheriting from `PackageHandler`:

```python
from plugin_system import PackageHandler

class MyCustomHandler(PackageHandler):
    def can_handle(self, package_type: str) -> bool:
        return package_type == "my_package_type"
    
    def clone(self, workspace_path: str, package_config: Dict[str, Any]) -> bool:
        # Implement cloning logic
        return True
    
    def configure(self, workspace_path: str, package_config: Dict[str, Any]) -> bool:
        # Implement configuration logic
        return True
    
    def validate(self, workspace_path: str, package_config: Dict[str, Any]) -> bool:
        # Implement validation logic
        return True
```

2. Register the handler:

```python
from plugin_system import PluginManager

manager = PluginManager()
manager.register_handler(MyCustomHandler())
```

## 📊 Progress Tracking and Reporting

### Real-time Progress

The tool tracks progress for each step:
- Step status (pending, in_progress, completed, failed, skipped)
- Duration for each step
- Retry counts
- Error messages

### JSON Reports

Reports are saved in JSON format with:
- Session information
- Step-by-step results
- Success rates
- Duration statistics
- Errors and warnings

Example report structure:
```json
{
  "generated_at": "2024-01-15T10:30:00",
  "sessions": [
    {
      "session_id": "robot1_1705312200",
      "robot_name": "robot1",
      "status": "completed",
      "success_rate": 1.0,
      "duration": 1250.5,
      "steps": [...]
    }
  ]
}
```

## ⏪ Rollback System

The tool supports automatic rollback on failure:

1. **State Snapshots**: Created at critical points:
   - Before dependency installation
   - After package cloning
   - After workspace build
   - After configuration

2. **Automatic Rollback**: On failure, automatically rolls back to last successful state

3. **Manual Rollback**: Can manually rollback to specific snapshots

## 🔄 Retry Mechanisms

### Retry Strategies

- **Fixed**: Constant delay between retries
- **Exponential**: Exponential backoff (default)
- **Linear**: Linear increase in delay

### Configuration

```yaml
global:
  retry_attempts: 3
  retry_delay: 5  # Initial delay in seconds
```

## 🤖 Multi-Robot Provisioning

### Sequential Provisioning

```yaml
global:
  parallel_provisioning: false
```

Robots are provisioned one at a time.

### Parallel Provisioning

```yaml
global:
  parallel_provisioning: true
  max_parallel: 3  # Maximum concurrent robots
```

Multiple robots are provisioned simultaneously with configurable concurrency limit.

## 📝 Post-Installation Setup

After successful provisioning:

### 1. **Source the Workspace**

Add to `~/.bashrc` on remote vehicle:

```bash
source /opt/ros/humble/setup.bash  # Replace with your ROS2 distro
source ~/ros2_ws/install/setup.bash
```

### 2. **Customize Packages**

Replace template packages with your specific implementations:

```bash
cd ~/ros2_ws/src
rm -rf <template_package>
git clone <your_package_url>
cd ~/ros2_ws
colcon build --symlink-install
```

### 3. **Launch NAV2**

```bash
ros2 launch nav2_bringup navigation_launch.py \
  params_file:=~/ros2_ws/src/nav2_config/nav2_params.yaml
```

### 4. **Launch RViz2**

```bash
rviz2 -d ~/ros2_ws/rviz_config/default.rviz
```

## 🐛 Troubleshooting

### Connection Issues

**Problem**: Cannot connect to remote host

**Solutions**:
- Verify SSH server: `sudo systemctl status ssh`
- Check firewall: `sudo ufw status`
- Test SSH manually: `ssh username@host`
- Verify key permissions: `chmod 600 ~/.ssh/id_rsa`
- Check network connectivity

**Problem**: Authentication failed

**Solutions**:
- Verify credentials
- Check SSH key format
- Ensure user has SSH access
- Review SSH server logs: `sudo journalctl -u ssh`

### Pre-flight Check Failures

**Problem**: Pre-flight checks fail

**Solutions**:
- **Disk Space**: Free up space or increase disk
- **Memory**: Close other applications
- **Sudo Access**: Ensure user is in sudoers
- **Internet**: Check network connection
- **Python**: Install Python 3.8+

### Installation Issues

**Problem**: Package installation fails

**Solutions**:
- Check internet connectivity
- Verify sudo privileges: `sudo -v`
- Update package lists: `sudo apt-get update`
- Check disk space: `df -h`
- Review apt sources

**Problem**: ROS2 distribution not detected

**Solutions**:
- Install ROS2 manually if needed
- Verify installation: `ls /opt/ros/`
- Check ROS2 setup: `source /opt/ros/humble/setup.bash && echo $ROS_DISTRO`

### Build Issues

**Problem**: Workspace build fails

**Solutions**:
- Install missing dependencies: `rosdep install --from-paths src --ignore-src -r -y`
- Verify packages cloned: `ls -la ~/ros2_ws/src/`
- Check build logs: `colcon build --event-handlers console_direct+`
- Ensure sufficient disk space
- Verify ROS2 environment sourced

### Retry and Rollback

**Problem**: Retries exhausted

**Solutions**:
- Check error messages in logs
- Verify network stability
- Increase retry attempts in config
- Check system resources
- Review detailed error logs

**Problem**: Rollback needed

**Solutions**:
- Automatic rollback on failure (if enabled)
- Manual rollback via state manager
- Check state snapshots: `.provisioning_state/`
- Review rollback logs

### Progress Tracking Issues

**Problem**: Progress not updating

**Solutions**:
- Check log file: `provisioning.log`
- Verify report file path
- Check file permissions
- Review session IDs

## 🔧 Customization

### Custom Robot Types

Add robot type configurations in your config file:

```yaml
robots:
  - name: "custom_robot"
    robot_type: "custom_type"
    # Custom configuration
```

### Custom Package Handlers

See Plugin System section above.

### Custom Pre-flight Checks

Add methods to `PreflightChecker` class:

```python
def check_custom_requirement(self) -> CheckResult:
    # Implement check
    return CheckResult(name="Custom Check", passed=True, message="OK")
```

### Custom Retry Strategies

Modify `RetryHandler.calculate_delay()` to add new strategies.

## 🔒 Security Considerations

- **SSH Keys**: Prefer SSH key authentication over passwords
- **Key Permissions**: Ensure SSH keys have correct permissions (600)
- **Sudo Access**: The tool requires sudo access; ensure user is trusted
- **Network Security**: Use VPN or secure network for remote connections
- **Firewall**: Configure firewall rules appropriately
- **Credentials**: Never commit passwords or keys to version control
- **Config Files**: Keep configuration files secure
- **State Files**: State files may contain sensitive information

## 📁 Project Structure

```
Remote_ROS2_Provisioner/
├── provision_ros2.py              # Original simple version
├── provision_ros2_enhanced.py     # Enhanced version with all features
├── config_manager.py              # Configuration management
├── progress_tracker.py            # Progress tracking and reporting
├── retry_handler.py               # Retry mechanisms
├── preflight_checker.py           # Pre-flight system checks
├── plugin_system.py               # Plugin architecture
├── state_manager.py               # State management and rollback
├── requirements.txt               # Python dependencies
├── example_config.yaml            # Example configuration file
├── example_usage.sh               # Usage examples
├── ARCHITECTURE.md                # Architecture documentation
├── README.md                      # This file
└── .gitignore                     # Git ignore rules
```

## 🧪 Testing

### Unit Testing

Test individual components:

```bash
python -m pytest tests/
```

### Integration Testing

Test component interactions:

```bash
python -m pytest tests/integration/
```

### Manual Testing

1. Test with single robot
2. Test with multiple robots (sequential)
3. Test with multiple robots (parallel)
4. Test error scenarios
5. Test rollback functionality

## 📈 Performance

### Parallel Provisioning

- Configurable thread pool size
- Resource-aware execution
- Progress tracking per robot
- Error isolation

### Optimization Tips

- Use SSH keys instead of passwords
- Enable parallel provisioning for multiple robots
- Adjust retry delays based on network speed
- Monitor system resources during provisioning

## 🤝 Contributing

When contributing:

1. Test on clean Ubuntu installations
2. Verify compatibility with multiple ROS2 distributions
3. Update documentation for new features
4. Follow Python PEP 8 style guidelines
5. Add error handling for edge cases
6. Include unit tests for new features
7. Update architecture documentation

## 📄 License

This tool is provided as-is for autonomous vehicle ROS2 provisioning. Customize as needed for your specific use case.

## 🆘 Support

For issues and questions:

1. Check troubleshooting section above
2. Review `ARCHITECTURE.md` for system details
3. Check ROS2 documentation: https://docs.ros.org/
4. Check NAV2 documentation: https://navigation.ros.org/
5. Review package-specific documentation
6. Check log files for detailed error messages
7. Review JSON reports for session details

## 📚 Additional Resources

- **Architecture Documentation**: See `ARCHITECTURE.md`
- **Example Configuration**: See `example_config.yaml`
- **Usage Examples**: See `example_usage.sh`
- **ROS2 Documentation**: https://docs.ros.org/
- **NAV2 Documentation**: https://navigation.ros.org/

## 🎯 Version History

### v2.0.0 (Enhanced Version)
- YAML configuration support
- Progress tracking and reporting
- Retry mechanisms with multiple strategies
- Plugin system for extensibility
- Pre-flight system checks
- State management and rollback
- Multi-robot support (sequential and parallel)
- Enhanced logging and error handling

### v1.0.0 (Original Version)
- Basic SSH connection handling
- Automated dependency installation
- Encoder wheels and lidar package cloning
- NAV2/RViz2 configuration
- Basic validation testing

---

**Note**: This tool is designed for autonomous vehicle provisioning. Ensure you have proper authorization before provisioning remote systems. Always test in a development environment before deploying to production vehicles.
