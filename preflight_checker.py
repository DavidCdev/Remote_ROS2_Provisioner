"""
Pre-flight System Checks
Validates system requirements before provisioning
"""

import logging
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class CheckResult:
    """Result of a pre-flight check"""
    name: str
    passed: bool
    message: str
    severity: str = "error"  # error, warning, info


class PreflightChecker:
    """Performs pre-flight checks on remote system"""
    
    def __init__(self, ssh_client):
        """
        Initialize PreflightChecker
        
        Args:
            ssh_client: SSH client connection
        """
        self.client = ssh_client
        self.checks: List[CheckResult] = []
    
    def execute_command(self, command: str) -> Tuple[str, str, int]:
        """Execute command on remote host"""
        try:
            stdin, stdout, stderr = self.client.exec_command(command)
            exit_code = stdout.channel.recv_exit_status()
            stdout_text = stdout.read().decode('utf-8')
            stderr_text = stderr.read().decode('utf-8')
            return stdout_text, stderr_text, exit_code
        except Exception as e:
            return "", str(e), -1
    
    def check_os(self) -> CheckResult:
        """Check operating system compatibility"""
        stdout, stderr, exit_code = self.execute_command("lsb_release -rs 2>/dev/null || cat /etc/os-release | grep VERSION_ID | cut -d '\"' -f 2")
        
        if exit_code != 0:
            return CheckResult(
                name="OS Detection",
                passed=False,
                message="Cannot detect OS version",
                severity="error"
            )
        
        version = stdout.strip()
        # Check for Ubuntu 20.04 or 22.04
        if "20.04" in version or "22.04" in version:
            return CheckResult(
                name="OS Compatibility",
                passed=True,
                message=f"Ubuntu {version} detected (compatible)",
                severity="info"
            )
        else:
            return CheckResult(
                name="OS Compatibility",
                passed=False,
                message=f"Ubuntu {version} detected (may not be fully compatible)",
                severity="warning"
            )
    
    def check_disk_space(self, required_gb: int = 10) -> CheckResult:
        """Check available disk space"""
        stdout, stderr, exit_code = self.execute_command("df -BG / | tail -1 | awk '{print $4}' | sed 's/G//'")
        
        if exit_code != 0:
            return CheckResult(
                name="Disk Space",
                passed=False,
                message="Cannot check disk space",
                severity="error"
            )
        
        try:
            available_gb = int(stdout.strip())
            if available_gb >= required_gb:
                return CheckResult(
                    name="Disk Space",
                    passed=True,
                    message=f"{available_gb}GB available (>= {required_gb}GB required)",
                    severity="info"
                )
            else:
                return CheckResult(
                    name="Disk Space",
                    passed=False,
                    message=f"Only {available_gb}GB available (need {required_gb}GB)",
                    severity="error"
                )
        except ValueError:
            return CheckResult(
                name="Disk Space",
                passed=False,
                message="Cannot parse disk space",
                severity="error"
            )
    
    def check_memory(self, required_gb: int = 2) -> CheckResult:
        """Check available memory"""
        stdout, stderr, exit_code = self.execute_command("free -g | grep Mem | awk '{print $2}'")
        
        if exit_code != 0:
            return CheckResult(
                name="Memory",
                passed=False,
                message="Cannot check memory",
                severity="error"
            )
        
        try:
            total_gb = int(stdout.strip())
            if total_gb >= required_gb:
                return CheckResult(
                    name="Memory",
                    passed=True,
                    message=f"{total_gb}GB total memory (>= {required_gb}GB required)",
                    severity="info"
                )
            else:
                return CheckResult(
                    name="Memory",
                    passed=False,
                    message=f"Only {total_gb}GB memory (need {required_gb}GB)",
                    severity="warning"
                )
        except ValueError:
            return CheckResult(
                name="Memory",
                passed=False,
                message="Cannot parse memory",
                severity="error"
            )
    
    def check_sudo_access(self) -> CheckResult:
        """Check sudo access"""
        stdout, stderr, exit_code = self.execute_command("sudo -n true 2>&1")
        
        if exit_code == 0:
            return CheckResult(
                name="Sudo Access",
                passed=True,
                message="Sudo access available",
                severity="info"
            )
        else:
            return CheckResult(
                name="Sudo Access",
                passed=False,
                message="Sudo access required but not available",
                severity="error"
            )
    
    def check_internet_connectivity(self) -> CheckResult:
        """Check internet connectivity"""
        stdout, stderr, exit_code = self.execute_command("ping -c 1 -W 2 8.8.8.8 > /dev/null 2>&1 && echo 'OK' || echo 'FAIL'")
        
        if "OK" in stdout:
            return CheckResult(
                name="Internet Connectivity",
                passed=True,
                message="Internet connection available",
                severity="info"
            )
        else:
            return CheckResult(
                name="Internet Connectivity",
                passed=False,
                message="No internet connection",
                severity="error"
            )
    
    def check_ssh_access(self) -> CheckResult:
        """Check SSH access"""
        if self.client:
            return CheckResult(
                name="SSH Access",
                passed=True,
                message="SSH connection established",
                severity="info"
            )
        else:
            return CheckResult(
                name="SSH Access",
                passed=False,
                message="SSH connection not established",
                severity="error"
            )
    
    def check_ros2_installation(self) -> CheckResult:
        """Check if ROS2 is already installed"""
        stdout, stderr, exit_code = self.execute_command("ls /opt/ros/ 2>/dev/null | head -1")
        
        if exit_code == 0 and stdout.strip():
            distro = stdout.strip()
            return CheckResult(
                name="ROS2 Installation",
                passed=True,
                message=f"ROS2 {distro} already installed",
                severity="info"
            )
        else:
            return CheckResult(
                name="ROS2 Installation",
                passed=False,
                message="ROS2 not installed (will be installed)",
                severity="info"
            )
    
    def check_python_version(self) -> CheckResult:
        """Check Python version"""
        stdout, stderr, exit_code = self.execute_command("python3 --version 2>&1")
        
        if exit_code != 0:
            return CheckResult(
                name="Python Version",
                passed=False,
                message="Python3 not found",
                severity="error"
            )
        
        version_str = stdout.strip()
        # Check for Python 3.8+
        try:
            version_parts = version_str.split()[1].split('.')
            major, minor = int(version_parts[0]), int(version_parts[1])
            if major >= 3 and minor >= 8:
                return CheckResult(
                    name="Python Version",
                    passed=True,
                    message=f"{version_str} (compatible)",
                    severity="info"
                )
            else:
                return CheckResult(
                    name="Python Version",
                    passed=False,
                    message=f"{version_str} (need Python 3.8+)",
                    severity="error"
                )
        except (ValueError, IndexError):
            return CheckResult(
                name="Python Version",
                passed=False,
                message=f"Cannot parse version: {version_str}",
                severity="warning"
            )
    
    def run_all_checks(self) -> Dict[str, List[CheckResult]]:
        """
        Run all pre-flight checks
        
        Returns:
            Dictionary with check results grouped by status
        """
        logger.info("Running pre-flight checks...")
        
        checks = [
            self.check_ssh_access(),
            self.check_os(),
            self.check_disk_space(),
            self.check_memory(),
            self.check_sudo_access(),
            self.check_internet_connectivity(),
            self.check_python_version(),
            self.check_ros2_installation()
        ]
        
        self.checks = checks
        
        results = {
            'passed': [c for c in checks if c.passed],
            'failed': [c for c in checks if not c.passed and c.severity == 'error'],
            'warnings': [c for c in checks if not c.passed and c.severity == 'warning']
        }
        
        return results
    
    def print_results(self, results: Optional[Dict[str, List[CheckResult]]] = None):
        """Print check results"""
        if results is None:
            results = {
                'passed': [c for c in self.checks if c.passed],
                'failed': [c for c in self.checks if not c.passed and c.severity == 'error'],
                'warnings': [c for c in self.checks if not c.passed and c.severity == 'warning']
            }
        
        print("\n" + "="*60)
        print("PRE-FLIGHT CHECK RESULTS")
        print("="*60)
        
        if results['passed']:
            print("\n✓ PASSED:")
            for check in results['passed']:
                print(f"  • {check.name}: {check.message}")
        
        if results['warnings']:
            print("\n⚠ WARNINGS:")
            for check in results['warnings']:
                print(f"  • {check.name}: {check.message}")
        
        if results['failed']:
            print("\n✗ FAILED:")
            for check in results['failed']:
                print(f"  • {check.name}: {check.message}")
        
        print("="*60 + "\n")
    
    def can_proceed(self, results: Optional[Dict[str, List[CheckResult]]] = None) -> bool:
        """Check if provisioning can proceed"""
        if results is None:
            results = {
                'failed': [c for c in self.checks if not c.passed and c.severity == 'error']
            }
        
        return len(results.get('failed', [])) == 0

