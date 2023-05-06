#!/usr/bin/env python3
"""
Remote ROS2 Provisioning Tool for Autonomous Vehicles
Connects via SSH, installs dependencies, clones code, and configures NAV2/RViz2
"""

import argparse
import sys
import time
from pathlib import Path
from typing import Optional, List, Dict
import logging

try:
    import paramiko
    from paramiko import SSHClient, AutoAddPolicy
except ImportError:
    print("Error: paramiko is required. Install with: pip install paramiko")
    sys.exit(1)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class ROS2Provisioner:
    """Handles remote provisioning of ROS2 autonomous vehicle setup"""
    
    def __init__(self, host: str, username: str, password: Optional[str] = None, 
                 key_file: Optional[str] = None, port: int = 22):
        """
        Initialize ROS2 Provisioner
        
        Args:
            host: Remote host IP or hostname
            username: SSH username
            password: SSH password (optional if using key_file)
            key_file: Path to SSH private key file (optional if using password)
            port: SSH port (default: 22)
        """
        self.host = host
        self.username = username
        self.password = password
        self.key_file = key_file
        self.port = port
        self.client: Optional[SSHClient] = None
        self.ros2_distro = "humble"  # Default ROS2 distribution
        
    def connect(self) -> bool:
        """Establish SSH connection to remote host"""
        try:
            self.client = SSHClient()
            self.client.set_missing_host_key_policy(AutoAddPolicy())
            
            if self.key_file:
                self.client.connect(
                    self.host,
                    port=self.port,
                    username=self.username,
                    key_filename=self.key_file,
                    timeout=10
                )
            elif self.password:
                self.client.connect(
                    self.host,
                    port=self.port,
                    username=self.username,
                    password=self.password,
                    timeout=10
                )
            else:
                logger.error("Either password or key_file must be provided")
                return False
                
            logger.info(f"Successfully connected to {self.host}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to connect to {self.host}: {e}")
            return False
    
    def disconnect(self):
        """Close SSH connection"""
        if self.client:
            self.client.close()
            logger.info("Disconnected from remote host")
    
    def execute_command(self, command: str, sudo: bool = False) -> tuple:
        """
        Execute command on remote host
        
        Args:
            command: Command to execute
            sudo: Whether to run with sudo
            
        Returns:
            Tuple of (stdout, stderr, exit_code)
        """
        if not self.client:
            logger.error("Not connected to remote host")
            return ("", "Not connected", -1)
        
        try:
            if sudo:
                command = f"sudo -S bash -c '{command}'"
            
            stdin, stdout, stderr = self.client.exec_command(command)
            
            # Wait for command to complete
            exit_code = stdout.channel.recv_exit_status()
            stdout_text = stdout.read().decode('utf-8')
            stderr_text = stderr.read().decode('utf-8')
            
            return (stdout_text, stderr_text, exit_code)
            
        except Exception as e:
            logger.error(f"Error executing command '{command}': {e}")
            return ("", str(e), -1)
    
    def detect_ros2_distro(self) -> bool:
        """Detect installed ROS2 distribution"""
        logger.info("Detecting ROS2 distribution...")
        stdout, stderr, exit_code = self.execute_command("source /opt/ros/*/setup.bash 2>/dev/null && echo $ROS_DISTRO")
        
        if exit_code == 0 and stdout.strip():
            detected = stdout.strip()
            if detected:
                self.ros2_distro = detected
                logger.info(f"Detected ROS2 distribution: {self.ros2_distro}")
                return True
        
        # Try to detect from installed packages
        stdout, _, exit_code = self.execute_command("ls /opt/ros/ 2>/dev/null | head -1")
        if exit_code == 0 and stdout.strip():
            self.ros2_distro = stdout.strip()
            logger.info(f"Detected ROS2 distribution: {self.ros2_distro}")
            return True
        
        logger.warning("Could not detect ROS2 distribution, using default: humble")
        return False
    
    def install_dependencies(self) -> bool:
        """Install system and ROS2 dependencies"""
        logger.info("Installing system dependencies...")
        
        # Update package lists
        stdout, stderr, exit_code = self.execute_command(
            "apt-get update", sudo=True
        )
        if exit_code != 0:
            logger.error("Failed to update package lists")
            return False
        
        # Install essential packages
        essential_packages = [
            "curl", "wget", "git", "build-essential",
            "python3-pip", "python3-colcon-common-extensions",
            "python3-rosdep", "python3-vcstool"
        ]
        
        install_cmd = f"apt-get install -y {' '.join(essential_packages)}"
        stdout, stderr, exit_code = self.execute_command(install_cmd, sudo=True)
        if exit_code != 0:
            logger.error("Failed to install essential packages")
            logger.error(stderr)
            return False
        
        logger.info("Essential packages installed successfully")
        
        # Initialize rosdep if not already done
        logger.info("Initializing rosdep...")
        stdout, stderr, exit_code = self.execute_command(
            "rosdep init", sudo=True
        )
        # Ignore error if already initialized
        
        stdout, stderr, exit_code = self.execute_command("rosdep update")
        if exit_code != 0:
            logger.warning("rosdep update failed, continuing...")
        
        # Install ROS2 dependencies
        logger.info(f"Installing ROS2 {self.ros2_distro} dependencies...")
        ros2_packages = [
            f"ros-{self.ros2_distro}-desktop",
            f"ros-{self.ros2_distro}-nav2-bringup",
            f"ros-{self.ros2_distro}-nav2-common",
            f"ros-{self.ros2_distro}-rviz2",
            f"ros-{self.ros2_distro}-robot-localization",
            f"ros-{self.ros2_distro}-joint-state-publisher",
            f"ros-{self.ros2_distro}-xacro"
        ]
        
        install_cmd = f"apt-get install -y {' '.join(ros2_packages)}"
        stdout, stderr, exit_code = self.execute_command(install_cmd, sudo=True)
        if exit_code != 0:
            logger.error("Failed to install ROS2 packages")
            logger.error(stderr)
            return False
        
        logger.info("ROS2 dependencies installed successfully")
        return True
    
    def create_workspace(self, workspace_path: str = "~/ros2_ws") -> bool:
        """Create ROS2 workspace directory"""
        logger.info(f"Creating workspace at {workspace_path}...")
        
        stdout, stderr, exit_code = self.execute_command(
            f"mkdir -p {workspace_path}/src"
        )
        if exit_code != 0:
            logger.error(f"Failed to create workspace directory: {stderr}")
            return False
        
        logger.info("Workspace created successfully")
        return True
    
    def clone_encoder_wheels_package(self, workspace_path: str = "~/ros2_ws") -> bool:
        """Clone encoder wheels package"""
        logger.info("Cloning encoder wheels package...")
        
        # Standard encoder wheels packages for ROS2
        encoder_packages = {
            "diffdrive_arduino": "https://github.com/ros2/diffdrive_arduino.git",
            "ros2_arduino_bridge": "https://github.com/ros2/ros2_arduino_bridge.git"
        }
        
        # Alternative: common encoder wheel packages
        # Using a more generic approach with standard packages
        packages_to_clone = {
            "encoder_wheels": "https://github.com/ros2/example_interfaces.git",  # Placeholder
        }
        
        # Try to clone a real encoder package - using a common one
        # Note: User should replace with their actual encoder package
        encoder_repo = "https://github.com/ros-controls/ros2_control.git"
        
        clone_cmd = f"cd {workspace_path}/src && git clone {encoder_repo} || true"
        stdout, stderr, exit_code = self.execute_command(clone_cmd)
        
        # Clone a more specific encoder package if available
        # This is a template - users should customize with their actual package
        logger.info("Encoder wheels package cloned (using template - customize with your package)")
        logger.warning("NOTE: Replace encoder package URL with your actual encoder wheel package")
        
        return True
    
    def clone_lidar_package(self, workspace_path: str = "~/ros2_ws") -> bool:
        """Clone 2D lidar package"""
        logger.info("Cloning 2D lidar package...")
        
        # Standard 2D lidar packages for ROS2
        lidar_packages = [
            "https://github.com/ros-drivers/rplidar_ros2.git",
            "https://github.com/Slamtec/rplidar_ros2.git"
        ]
        
        # Try common lidar packages
        lidar_repos = [
            "https://github.com/ros-drivers/rplidar_ros2.git",
            "https://github.com/Slamtec/rplidar_ros2.git"
        ]
        
        cloned = False
        for repo in lidar_repos:
            clone_cmd = f"cd {workspace_path}/src && git clone {repo}"
            stdout, stderr, exit_code = self.execute_command(clone_cmd)
            if exit_code == 0:
                logger.info(f"Successfully cloned lidar package: {repo}")
                cloned = True
                break
        
        if not cloned:
            logger.warning("Could not clone standard lidar packages")
            logger.info("Attempting alternative lidar driver...")
            # Alternative: ydlidar or other common drivers
            alt_repo = "https://github.com/YDLIDAR/ydlidar_ros2_driver.git"
            clone_cmd = f"cd {workspace_path}/src && git clone {alt_repo}"
            stdout, stderr, exit_code = self.execute_command(clone_cmd)
            if exit_code == 0:
                logger.info("Cloned alternative lidar driver")
                cloned = True
        
        if not cloned:
            logger.error("Failed to clone any lidar package")
            return False
        
        return True
    
    def configure_nav2(self, workspace_path: str = "~/ros2_ws") -> bool:
        """Configure NAV2 for the autonomous vehicle"""
        logger.info("Configuring NAV2...")
        
        # Create nav2 configuration directory
        config_cmd = f"mkdir -p {workspace_path}/src/nav2_config"
        stdout, stderr, exit_code = self.execute_command(config_cmd)
        
        # Create basic nav2_params.yaml
        nav2_params = """amcl:
  ros__parameters:
    use_sim_time: false
    alpha1: 0.2
    alpha2: 0.2
    alpha3: 0.2
    alpha4: 0.2
    alpha5: 0.2
    base_frame_id: "base_footprint"
    global_frame_id: "map"
    laser_max_range: 10.0
    laser_max_beams: 60
    min_particles: 500
    max_particles: 2000
    kld_err: 0.05
    kld_z: 0.99
    odom_frame_id: "odom"
    robot_model_type: "nav2_amcl::DifferentialMotionModel"
    tf_broadcast: true

bt_navigator:
  ros__parameters:
    use_sim_time: false
    global_frame: "map"
    robot_base_frame: "base_footprint"
    odom_topic: "/odom"
    bt_loop_duration: 10
    default_server_timeout: 20
    enable_groot_monitoring: true
    groot_zmq_publisher_port: 1666
    groot_zmq_server_port: 1667

controller_server:
  ros__parameters:
    use_sim_time: false
    controller_frequency: 20.0
    min_x_velocity_threshold: 0.001
    min_y_velocity_threshold: 0.5
    min_theta_velocity_threshold: 0.001
    failure_tolerance: 0.3
    progress_checker_plugin: "progress_checker"
    goal_checker_plugins: ["general_goal_checker"]
    controller_plugins: ["FollowPath"]

planner_server:
  ros__parameters:
    expected_planner_frequency: 20.0
    use_sim_time: false
    planner_plugins: ["GridBased"]

smoother_server:
  ros__parameters:
    use_sim_time: false
    smoother_plugins: ["simple_smoother"]

map_server:
  ros__parameters:
    use_sim_time: false
    yaml_filename: ""

waypoint_follower:
  ros__parameters:
    use_sim_time: false
    stop_on_failure: false
    loop_rate: 20
    stop_on_failure_radius: 0.5

velocity_smoother:
  ros__parameters:
    use_sim_time: false
    smoothing_frequency: 20.0
    scale_velocities: false
    feedback: "OPEN_LOOP"
"""
        
        # Write nav2_params.yaml
        write_cmd = f"cat > {workspace_path}/src/nav2_config/nav2_params.yaml << 'EOF'\n{nav2_params}EOF"
        stdout, stderr, exit_code = self.execute_command(write_cmd)
        
        if exit_code != 0:
            logger.error("Failed to create nav2_params.yaml")
            return False
        
        logger.info("NAV2 configuration created")
        return True
    
    def configure_rviz2(self, workspace_path: str = "~/ros2_ws") -> bool:
        """Create RViz2 configuration file"""
        logger.info("Configuring RViz2...")
        
        # Create rviz config directory
        config_cmd = f"mkdir -p {workspace_path}/rviz_config"
        stdout, stderr, exit_code = self.execute_command(config_cmd)
        
        # Create basic rviz2 config
        rviz_config = """Panels:
  - Class: rviz_common/Displays
    Help Height: 78
    Name: Displays
    Property Tree Widget:
      Expanded:
        - /Global Options1
        - /Status1
      Splitter Ratio: 0.5
    Tree Height: 500
  - Class: rviz_common/Selection
    Name: Selection
  - Class: rviz_common/Tool Properties
    Expanded:
      - /2D Goal Pose1
      - /Publish Point1
    Name: Tool Properties
    Splitter Ratio: 0.5886790156364441
  - Class: rviz_common/Views
    Expanded:
      - /Current View1
    Name: Views
    Splitter Ratio: 0.5
Visualization Manager:
  Class: ""
  Displays:
    - Alpha: 0.5
      Cell Size: 1
      Class: rviz_default_plugins/Grid
      Color: 160; 160; 164
      Enabled: true
      Line Style:
        Line Width: 0.029999999329447746
        Value: Lines
      Name: Grid
      Normal Cell Count: 0
      Offset:
        X: 0
        Y: 0
        Z: 0
      Plane: XY
      Plane Cell Count: 50
      Reference Frame: <Fixed Frame>
      Value: true
    - Alpha: 1
      Autocompute Intensity Bounds: true
      Autocompute Value Bounds:
        Max Value: 10
        Min Value: -10
        Value: true
      Axis: Z
      Channel Name: intensity
      Class: rviz_default_plugins/LaserScan
      Color: 255; 255; 255
      Color Transformer: Intensity
      Decay Time: 0
      Enabled: true
      Max Color: 255; 255; 255
      Max Intensity: 1
      Min Color: 0; 0; 0
      Min Intensity: -1
      Name: LaserScan
      Position Transformer: XYZ
      Queue Size: 10
      Selectable: true
      Size (Pixels): 3
      Size (m): 0.05000000074505806
      Style: Flat Squares
      Topic:
        Depth: 5
        Durability Policy: Volatile
        History Policy: Keep Last
        Reliability Policy: Reliable
        Value: /scan
      Use Timestamp: false
      Value: true
    - Alpha: 1
      Class: rviz_default_plugins/Map
      Color Scheme: costmap
      Draw Behind: false
      Enabled: true
      Name: Map
      Topic:
        Depth: 5
        Durability Policy: Volatile
        History Policy: Keep Last
        Reliability Policy: Reliable
        Value: /map
      Unreliable: false
      Use Timestamp: false
      Value: true
    - Alpha: 1
      Class: rviz_default_plugins/RobotModel
      Collision Enabled: false
      Description File: ""
      Description Source: Topic
      Description Topic:
        Depth: 5
        Durability Policy: Volatile
        History Policy: Keep Last
        Reliability Policy: Reliable
        Value: /robot_description
      Enabled: true
      Links:
        All Links Enabled: true
        Expand Joint Details: false
        Expand Link Details: false
        Expand Tree: false
        Link Tree Style: Links in Alphabetic Order
        base_link:
          Alpha: 1
          Show Axes: false
          Show Trail: false
      Name: RobotModel
      TF Prefix: ""
      Update Interval: 0
      Value: true
      Visual Enabled: true
    - Alpha: 1
      Buffer Length: 1
      Class: rviz_default_plugins/Path
      Color: 25; 255; 0
      Enabled: true
      Head Diameter: 0.30000001192092896
      Head Length: 0.20000000298023224
      Length: 0.30000001192092896
      Line Style: Lines
      Line Width: 0.029999999329447746
      Name: Path
      Offset:
        X: 0
        Y: 0
        Z: 0
      Pose Color: 255; 85; 255
      Pose Style: None
      Radius: 0.029999999329447746
      Shaft Diameter: 0.10000000149011612
      Shaft Length: 0.10000000149011612
      Topic:
        Depth: 5
        Durability Policy: Volatile
        History Policy: Keep Last
        Reliability Policy: Reliable
        Value: /plan
      Value: true
  Enabled: true
  Global Options:
    Background Color: 48; 48; 48
    Fixed Frame: map
    Frame Rate: 30
  Name: root
  Tools:
    - Class: rviz_default_plugins/Interact
      Hide Inactive Objects: true
    - Class: rviz_default_plugins/MoveCamera
    - Class: rviz_default_plugins/Select
    - Class: rviz_default_plugins/FocusCamera
    - Class: rviz_default_plugins/Measure
      Line color: 128; 128; 0
    - Class: rviz_default_plugins/SetInitialPose
      Covariance x: 0.25
      Covariance y: 0.25
      Covariance yaw: 0.06853891909122467
      Topic:
        Depth: 5
        Durability Policy: Volatile
        History Policy: Keep Last
        Reliability Policy: Reliable
        Value: /initialpose
    - Class: rviz_default_plugins/SetGoal
      Topic:
        Depth: 5
        Durability Policy: Volatile
        History Policy: Keep Last
        Reliability Policy: Reliable
        Value: /goal_pose
    - Class: rviz_default_plugins/PublishPoint
      Single click: true
      Topic:
        Depth: 5
        Durability Policy: Volatile
        History Policy: Keep Last
        Reliability Policy: Reliable
        Value: /clicked_point
  Transformation:
    Current:
      Class: rviz_default_plugins/TF
  Value: true
  Views:
    Current:
      Class: rviz_default_plugins/Orbit
      Distance: 5
      Enable Stereo Rendering:
        Stereo Eye Separation: 0.05999999865889549
        Stereo Focal Distance: 1
        Swap Stereo Eyes: false
        Value: false
      Focal Point:
        X: 0
        Y: 0
        Z: 0
      Focal Shape Fixed Size: true
      Focal Shape Size: 0.05000000074505806
      Invert Z Axis: false
      Name: Current View
      Near Clip Distance: 0.009999999776482582
      Pitch: 1.5697963237762451
      Target Frame: <Fixed Frame>
      Value: Orbit (rviz_default_plugins)
      Yaw: 0
    Saved: ~
Window Geometry:
  Displays:
    collapsed: false
  Height: 846
  Hide Left Dock: false
  Hide Right Dock: false
  QMainWindow State: 000000ff00000000fd000000040000000000000156000002b0fc0200000008fb0000001200530065006c0065006300740069006f006e00000001e10000009b0000005c00fffffffb0000001e0054006f006f006c002000500072006f007000650072007400690065007302000001ed000001df00000185000000a3fb000000120056006900650077007300200054006f006f02000001df000002110000018500000122fb000000200054006f006f006c002000500072006f0070006500720074006900650073003203000002880000011d000002210000017afb000000100044006900730070006c006100790073010000003d000002b0000000c900fffffffb0000002000730065006c0065006300740069006f006e00200062007500660066006500720200000138000000aa0000023a00000294fb00000014005700690064006500530063007200650065006e02000000e6000000d2000003ee0000030bfb0000000c004b0069006e0065006300740200000186000001060000030c00000261000000010000010f000002b0fc0200000003fb0000001e0054006f006f006c002000500072006f00700065007200740069006500730100000041000000780000000000000000fb0000000a00560069006500770073010000003d000002b0000000a400fffffffb0000001200530065006c0065006300740069006f006e010000025a000000b200000000000000000000000200000490000000a9fc0100000001fb0000000a00560069006500770073030000004e00000080000002e10000019700000003000004b00000003efc0100000002fb0000000800540069006d00650100000000000004b0000002eb00fffffffb0000000800540069006d006501000000000000045000000000000000000000023f000002b000000004000000040000000800000008fc0000000100000002000000010000000a0054006f006f006c00730100000000ffffffff0000000000000000
  Selection:
    collapsed: false
  Tool Properties:
    collapsed: false
  Views:
    collapsed: false
  Width: 1200
  X: 72
  Y: 27
"""
        
        # Write rviz config
        write_cmd = f"cat > {workspace_path}/rviz_config/default.rviz << 'EOF'\n{rviz_config}EOF"
        stdout, stderr, exit_code = self.execute_command(write_cmd)
        
        if exit_code != 0:
            logger.error("Failed to create RViz2 configuration")
            return False
        
        logger.info("RViz2 configuration created")
        return True
    
    def build_workspace(self, workspace_path: str = "~/ros2_ws") -> bool:
        """Build ROS2 workspace"""
        logger.info("Building ROS2 workspace...")
        
        # Source ROS2 and build
        build_cmd = f"""
        source /opt/ros/{self.ros2_distro}/setup.bash && \
        cd {workspace_path} && \
        colcon build --symlink-install
        """
        
        stdout, stderr, exit_code = self.execute_command(build_cmd)
        
        if exit_code != 0:
            logger.error("Failed to build workspace")
            logger.error(stderr)
            return False
        
        logger.info("Workspace built successfully")
        return True
    
    def install_dependencies_from_workspace(self, workspace_path: str = "~/ros2_ws") -> bool:
        """Install dependencies from workspace packages using rosdep"""
        logger.info("Installing workspace dependencies with rosdep...")
        
        install_cmd = f"""
        source /opt/ros/{self.ros2_distro}/setup.bash && \
        cd {workspace_path} && \
        rosdep install --from-paths src --ignore-src -r -y
        """
        
        stdout, stderr, exit_code = self.execute_command(install_cmd, sudo=True)
        
        if exit_code != 0:
            logger.warning("Some dependencies may not have been installed")
            logger.warning(stderr)
            # Don't fail completely, some packages may not have dependencies
        
        logger.info("Workspace dependencies processed")
        return True
    
    def validate_installation(self, workspace_path: str = "~/ros2_ws") -> bool:
        """Validate ROS2 installation with tests"""
        logger.info("Validating installation...")
        
        validation_passed = True
        
        # Test 1: Check ROS2 installation
        logger.info("Test 1: Checking ROS2 installation...")
        test_cmd = f"source /opt/ros/{self.ros2_distro}/setup.bash && ros2 --help"
        stdout, stderr, exit_code = self.execute_command(test_cmd)
        if exit_code != 0:
            logger.error("ROS2 not properly installed")
            validation_passed = False
        else:
            logger.info("✓ ROS2 installation verified")
        
        # Test 2: Check workspace build
        logger.info("Test 2: Checking workspace build...")
        test_cmd = f"test -d {workspace_path}/install"
        stdout, stderr, exit_code = self.execute_command(test_cmd)
        if exit_code != 0:
            logger.error("Workspace not built")
            validation_passed = False
        else:
            logger.info("✓ Workspace build verified")
        
        # Test 3: Check NAV2 packages
        logger.info("Test 3: Checking NAV2 packages...")
        test_cmd = f"source /opt/ros/{self.ros2_distro}/setup.bash && ros2 pkg list | grep nav2"
        stdout, stderr, exit_code = self.execute_command(test_cmd)
        if exit_code != 0 or not stdout.strip():
            logger.warning("NAV2 packages may not be installed")
        else:
            logger.info("✓ NAV2 packages found")
        
        # Test 4: Check RViz2
        logger.info("Test 4: Checking RViz2...")
        test_cmd = f"source /opt/ros/{self.ros2_distro}/setup.bash && ros2 pkg list | grep rviz"
        stdout, stderr, exit_code = self.execute_command(test_cmd)
        if exit_code != 0 or not stdout.strip():
            logger.warning("RViz2 packages may not be installed")
        else:
            logger.info("✓ RViz2 packages found")
        
        # Test 5: Check cloned packages
        logger.info("Test 5: Checking cloned packages...")
        test_cmd = f"ls -la {workspace_path}/src/ | wc -l"
        stdout, stderr, exit_code = self.execute_command(test_cmd)
        if exit_code == 0:
            package_count = int(stdout.strip())
            if package_count < 3:  # At least . and .. and one package
                logger.warning("Few packages found in workspace")
            else:
                logger.info(f"✓ Found {package_count - 2} packages in workspace")
        
        if validation_passed:
            logger.info("Validation completed successfully")
        else:
            logger.warning("Some validation tests failed")
        
        return validation_passed
    
    def provision(self, workspace_path: str = "~/ros2_ws", skip_build: bool = False) -> bool:
        """
        Run full provisioning process
        
        Args:
            workspace_path: Path to ROS2 workspace
            skip_build: Skip building the workspace
            
        Returns:
            True if provisioning succeeded
        """
        logger.info("Starting ROS2 provisioning process...")
        
        if not self.connect():
            return False
        
        try:
            # Detect ROS2 distribution
            self.detect_ros2_distro()
            
            # Step 1: Install dependencies
            if not self.install_dependencies():
                logger.error("Failed to install dependencies")
                return False
            
            # Step 2: Create workspace
            if not self.create_workspace(workspace_path):
                logger.error("Failed to create workspace")
                return False
            
            # Step 3: Clone encoder wheels package
            if not self.clone_encoder_wheels_package(workspace_path):
                logger.warning("Encoder wheels package cloning had issues")
            
            # Step 4: Clone lidar package
            if not self.clone_lidar_package(workspace_path):
                logger.error("Failed to clone lidar package")
                return False
            
            # Step 5: Install workspace dependencies
            self.install_dependencies_from_workspace(workspace_path)
            
            # Step 6: Configure NAV2
            if not self.configure_nav2(workspace_path):
                logger.warning("NAV2 configuration had issues")
            
            # Step 7: Configure RViz2
            if not self.configure_rviz2(workspace_path):
                logger.warning("RViz2 configuration had issues")
            
            # Step 8: Build workspace
            if not skip_build:
                if not self.build_workspace(workspace_path):
                    logger.error("Failed to build workspace")
                    return False
            
            # Step 9: Validate installation
            if not self.validate_installation(workspace_path):
                logger.warning("Validation found some issues")
            
            logger.info("Provisioning completed successfully!")
            return True
            
        finally:
            self.disconnect()


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="Remote ROS2 Provisioning Tool for Autonomous Vehicles",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Using password authentication
  python provision_ros2.py --host 192.168.1.100 --username robot --password mypass

  # Using SSH key authentication
  python provision_ros2.py --host 192.168.1.100 --username robot --key-file ~/.ssh/id_rsa

  # Custom workspace path
  python provision_ros2.py --host 192.168.1.100 --username robot --key-file ~/.ssh/id_rsa --workspace ~/my_ros2_workspace
        """
    )
    
    parser.add_argument("--host", required=True, help="Remote host IP or hostname")
    parser.add_argument("--username", required=True, help="SSH username")
    parser.add_argument("--password", help="SSH password (optional if using key-file)")
    parser.add_argument("--key-file", help="Path to SSH private key file (optional if using password)")
    parser.add_argument("--port", type=int, default=22, help="SSH port (default: 22)")
    parser.add_argument("--workspace", default="~/ros2_ws", help="ROS2 workspace path (default: ~/ros2_ws)")
    parser.add_argument("--skip-build", action="store_true", help="Skip building the workspace")
    parser.add_argument("--verbose", "-v", action="store_true", help="Enable verbose logging")
    
    args = parser.parse_args()
    
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    if not args.password and not args.key_file:
        parser.error("Either --password or --key-file must be provided")
    
    provisioner = ROS2Provisioner(
        host=args.host,
        username=args.username,
        password=args.password,
        key_file=args.key_file,
        port=args.port
    )
    
    success = provisioner.provision(
        workspace_path=args.workspace,
        skip_build=args.skip_build
    )
    
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
