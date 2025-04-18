# Architecture Documentation

## Overview

The Enhanced ROS2 Remote Provisioning Tool is a sophisticated, modular system for provisioning autonomous vehicles with ROS2. It features a plugin-based architecture, comprehensive error handling, progress tracking, and rollback capabilities.

## System Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Main Entry Point                         │
│              provision_ros2_enhanced.py                     │
└──────────────────────┬──────────────────────────────────────┘
                       │
        ┌──────────────┼──────────────┐
        │              │               │
        ▼              ▼               ▼
┌──────────────┐ ┌──────────────┐ ┌──────────────┐
│   Config     │ │   Progress   │ │    Retry      │
│   Manager    │ │   Tracker    │ │   Handler     │
└──────┬───────┘ └──────┬───────┘ └──────┬───────┘
       │                │                 │
       ▼                ▼                 ▼
┌─────────────────────────────────────────────────────────────┐
│              Enhanced ROS2 Provisioner                      │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐     │
│  │   Preflight  │  │    Plugin    │  │    State     │     │
│  │   Checker    │  │   Manager    │  │   Manager    │     │
│  └──────────────┘  └──────────────┘  └──────────────┘     │
└─────────────────────────────────────────────────────────────┘
                       │
                       ▼
              ┌─────────────────┐
              │   SSH Client     │
              │   (Paramiko)     │
              └─────────────────┘
                       │
                       ▼
              ┌─────────────────┐
              │  Remote Vehicle  │
              └─────────────────┘
```

## Component Details

### 1. Configuration Manager (`config_manager.py`)

**Purpose**: Manages YAML-based configuration files for robot profiles and global settings.

**Key Features**:
- YAML configuration parsing
- Robot profile management
- Template generation
- Configuration validation

**Classes**:
- `RobotProfile`: Dataclass representing a single robot configuration
- `ProvisioningConfig`: Global provisioning settings
- `ConfigManager`: Handles loading/saving configurations

### 2. Progress Tracker (`progress_tracker.py`)

**Purpose**: Tracks provisioning progress, generates reports, and manages session state.

**Key Features**:
- Step-by-step progress tracking
- Session management
- JSON report generation
- Progress visualization

**Classes**:
- `StepStatus`: Enum for step states (pending, in_progress, completed, failed, etc.)
- `StepResult`: Result of a provisioning step
- `ProvisioningSession`: Complete session data
- `ProgressTracker`: Main tracking class

### 3. Retry Handler (`retry_handler.py`)

**Purpose**: Implements retry logic with configurable strategies.

**Key Features**:
- Multiple retry strategies (fixed, exponential, linear)
- Configurable delays
- Exception filtering
- Decorator support

**Classes**:
- `RetryStrategy`: Enum for retry strategies
- `RetryHandler`: Main retry logic implementation

### 4. Pre-flight Checker (`preflight_checker.py`)

**Purpose**: Validates system requirements before provisioning.

**Key Features**:
- OS compatibility checks
- Disk space validation
- Memory checks
- Network connectivity
- Sudo access verification
- Python version checks

**Classes**:
- `CheckResult`: Result of a pre-flight check
- `PreflightChecker`: Main checking class

### 5. Plugin System (`plugin_system.py`)

**Purpose**: Extensible plugin architecture for custom package handlers.

**Key Features**:
- Plugin registration
- Dynamic handler selection
- Custom package support
- Extensible architecture

**Classes**:
- `PackageHandler`: Abstract base class for handlers
- `EncoderWheelsHandler`: Handler for encoder packages
- `LidarHandler`: Handler for lidar packages
- `CustomPackageHandler`: Handler for custom packages
- `PluginManager`: Manages all handlers

### 6. State Manager (`state_manager.py`)

**Purpose**: Manages provisioning state and enables rollback.

**Key Features**:
- State snapshots
- Rollback functionality
- State persistence
- Cleanup utilities

**Classes**:
- `StateType`: Enum for state types
- `StateManager`: Main state management class

### 7. Enhanced Provisioner (`provision_ros2_enhanced.py`)

**Purpose**: Main provisioning orchestrator integrating all components.

**Key Features**:
- Multi-robot support
- Parallel provisioning
- Integrated error handling
- Comprehensive logging

**Classes**:
- `EnhancedROS2Provisioner`: Main provisioning class

## Data Flow

### Single Robot Provisioning

1. **Configuration Loading**: Load robot profile from YAML or CLI
2. **Connection**: Establish SSH connection with retry
3. **Pre-flight Checks**: Validate system requirements
4. **ROS2 Detection**: Detect installed ROS2 distribution
5. **Dependency Installation**: Install system and ROS2 packages
6. **Workspace Creation**: Create ROS2 workspace structure
7. **Package Cloning**: Clone packages using plugin system
8. **Configuration**: Configure NAV2 and RViz2
9. **Building**: Build workspace with colcon
10. **Validation**: Validate installation
11. **Reporting**: Generate progress report

### Multi-Robot Provisioning

1. Load configuration with multiple robots
2. Create thread pool (if parallel enabled)
3. Provision each robot (parallel or sequential)
4. Collect results
5. Generate summary report

## Error Handling

### Retry Mechanism

- Configurable retry attempts
- Exponential backoff by default
- Exception-specific retry logic
- Per-operation retry configuration

### Rollback System

- State snapshots at critical points
- Automatic rollback on failure
- Manual rollback support
- State persistence

### Error Reporting

- Detailed error messages
- Step-level error tracking
- Session-level error aggregation
- JSON report generation

## Extension Points

### Adding Custom Package Handlers

1. Create a class inheriting from `PackageHandler`
2. Implement required methods:
   - `can_handle()`: Check if handler supports package type
   - `clone()`: Clone the package
   - `configure()`: Configure the package
   - `validate()`: Validate installation
3. Register handler with `PluginManager`

### Adding Pre-flight Checks

1. Add method to `PreflightChecker` class
2. Return `CheckResult` object
3. Add to `run_all_checks()` method

### Custom Retry Strategies

1. Add strategy to `RetryStrategy` enum
2. Implement delay calculation in `RetryHandler.calculate_delay()`

## Configuration Schema

### Global Settings

```yaml
global:
  default_ros2_distro: string
  default_workspace: string
  retry_attempts: int
  retry_delay: int
  parallel_provisioning: bool
  max_parallel: int
  log_level: string
  log_file: string
  report_file: string
  enable_rollback: bool
  preflight_checks: bool
```

### Robot Profile

```yaml
robots:
  - name: string
    host: string
    username: string
    password: string (optional)
    key_file: string (optional)
    port: int
    ros2_distro: string
    workspace_path: string
    robot_type: string
    encoder_package: string (optional)
    lidar_package: string (optional)
    timeout: int
    skip_steps: list
    custom_packages: list
    nav2_config: dict (optional)
```

## Performance Considerations

### Parallel Provisioning

- Configurable thread pool size
- Resource-aware execution
- Progress tracking per robot
- Error isolation

### Network Optimization

- Connection pooling
- Retry with backoff
- Timeout configuration
- Bandwidth awareness

### State Management

- Incremental snapshots
- Efficient rollback
- State cleanup
- Minimal overhead

## Security Considerations

- SSH key authentication preferred
- No password storage in configs
- Secure state file handling
- Connection timeout limits
- Input validation

## Testing Strategy

1. **Unit Tests**: Test individual components
2. **Integration Tests**: Test component interactions
3. **End-to-End Tests**: Test full provisioning flow
4. **Error Scenario Tests**: Test failure handling
5. **Performance Tests**: Test parallel provisioning

## Future Enhancements

- Docker/container support
- Web dashboard
- REST API
- Database integration
- Advanced monitoring
- Automated testing framework

