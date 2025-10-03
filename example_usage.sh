#!/bin/bash
# Example usage scripts for ROS2 Remote Provisioning Tool

# Example 1: Using password authentication
echo "Example 1: Password authentication"
echo "python provision_ros2.py --host 192.168.1.100 --username robot --password mypassword"
echo ""

# Example 2: Using SSH key authentication (recommended)
echo "Example 2: SSH key authentication"
echo "python provision_ros2.py --host 192.168.1.100 --username robot --key-file ~/.ssh/id_rsa"
echo ""

# Example 3: Custom workspace and verbose output
echo "Example 3: Custom workspace with verbose output"
echo "python provision_ros2.py --host 192.168.1.100 --username robot --key-file ~/.ssh/id_rsa --workspace ~/my_ros2_ws --verbose"
echo ""

# Example 4: Skip build (for testing)
echo "Example 4: Skip workspace build"
echo "python provision_ros2.py --host 192.168.1.100 --username robot --key-file ~/.ssh/id_rsa --skip-build"
echo ""

# Example 5: Custom SSH port
echo "Example 5: Custom SSH port"
echo "python provision_ros2.py --host 192.168.1.100 --username robot --key-file ~/.ssh/id_rsa --port 2222"
echo ""

echo "For more information, see README.md"

