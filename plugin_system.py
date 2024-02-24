"""
Plugin System for Custom Package Handlers
Allows extensibility for different robot types and custom packages
"""

import importlib
import inspect
from typing import Dict, List, Optional, Any, Callable
from abc import ABC, abstractmethod
import logging

logger = logging.getLogger(__name__)


class PackageHandler(ABC):
    """Base class for package handlers"""
    
    @abstractmethod
    def can_handle(self, package_type: str) -> bool:
        """Check if this handler can handle a package type"""
        pass
    
    @abstractmethod
    def clone(self, workspace_path: str, package_config: Dict[str, Any]) -> bool:
        """Clone the package"""
        pass
    
    @abstractmethod
    def configure(self, workspace_path: str, package_config: Dict[str, Any]) -> bool:
        """Configure the package"""
        pass
    
    @abstractmethod
    def validate(self, workspace_path: str, package_config: Dict[str, Any]) -> bool:
        """Validate the package installation"""
        pass


class EncoderWheelsHandler(PackageHandler):
    """Handler for encoder wheels packages"""
    
    def can_handle(self, package_type: str) -> bool:
        return package_type in ["encoder_wheels", "encoder", "odometry"]
    
    def clone(self, workspace_path: str, package_config: Dict[str, Any]) -> bool:
        """Clone encoder wheels package"""
        url = package_config.get('url')
        branch = package_config.get('branch', 'main')
        
        if not url:
            logger.error("Encoder package URL not provided")
            return False
        
        # Implementation would use SSH client to clone
        logger.info(f"Cloning encoder wheels package from {url}")
        return True
    
    def configure(self, workspace_path: str, package_config: Dict[str, Any]) -> bool:
        """Configure encoder wheels package"""
        logger.info("Configuring encoder wheels package")
        return True
    
    def validate(self, workspace_path: str, package_config: Dict[str, Any]) -> bool:
        """Validate encoder wheels package"""
        logger.info("Validating encoder wheels package")
        return True


class LidarHandler(PackageHandler):
    """Handler for lidar packages"""
    
    def can_handle(self, package_type: str) -> bool:
        return package_type in ["lidar", "laser_scan", "rplidar", "ydlidar"]
    
    def clone(self, workspace_path: str, package_config: Dict[str, Any]) -> bool:
        """Clone lidar package"""
        url = package_config.get('url')
        branch = package_config.get('branch', 'main')
        
        if not url:
            logger.error("Lidar package URL not provided")
            return False
        
        logger.info(f"Cloning lidar package from {url}")
        return True
    
    def configure(self, workspace_path: str, package_config: Dict[str, Any]) -> bool:
        """Configure lidar package"""
        logger.info("Configuring lidar package")
        return True
    
    def validate(self, workspace_path: str, package_config: Dict[str, Any]) -> bool:
        """Validate lidar package"""
        logger.info("Validating lidar package")
        return True


class CustomPackageHandler(PackageHandler):
    """Handler for custom packages"""
    
    def can_handle(self, package_type: str) -> bool:
        return package_type == "custom"
    
    def clone(self, workspace_path: str, package_config: Dict[str, Any]) -> bool:
        """Clone custom package"""
        url = package_config.get('url')
        name = package_config.get('name', 'custom_package')
        branch = package_config.get('branch', 'main')
        
        if not url:
            logger.error("Custom package URL not provided")
            return False
        
        logger.info(f"Cloning custom package {name} from {url}")
        return True
    
    def configure(self, workspace_path: str, package_config: Dict[str, Any]) -> bool:
        """Configure custom package"""
        logger.info(f"Configuring custom package")
        return True
    
    def validate(self, workspace_path: str, package_config: Dict[str, Any]) -> bool:
        """Validate custom package"""
        logger.info("Validating custom package")
        return True


class PluginManager:
    """Manages package handlers and plugins"""
    
    def __init__(self):
        """Initialize PluginManager"""
        self.handlers: List[PackageHandler] = []
        self._register_default_handlers()
    
    def _register_default_handlers(self):
        """Register default package handlers"""
        self.register_handler(EncoderWheelsHandler())
        self.register_handler(LidarHandler())
        self.register_handler(CustomPackageHandler())
    
    def register_handler(self, handler: PackageHandler):
        """Register a package handler"""
        self.handlers.append(handler)
        logger.info(f"Registered handler: {handler.__class__.__name__}")
    
    def load_plugin(self, plugin_path: str):
        """Load a plugin from a Python module"""
        try:
            module = importlib.import_module(plugin_path)
            for name, obj in inspect.getmembers(module):
                if (inspect.isclass(obj) and 
                    issubclass(obj, PackageHandler) and 
                    obj != PackageHandler):
                    handler = obj()
                    self.register_handler(handler)
                    logger.info(f"Loaded plugin: {plugin_path}.{name}")
        except Exception as e:
            logger.error(f"Failed to load plugin {plugin_path}: {e}")
    
    def get_handler(self, package_type: str) -> Optional[PackageHandler]:
        """Get handler for a package type"""
        for handler in self.handlers:
            if handler.can_handle(package_type):
                return handler
        return None
    
    def handle_package(self, package_type: str, workspace_path: str, 
                      package_config: Dict[str, Any]) -> bool:
        """Handle a package using appropriate handler"""
        handler = self.get_handler(package_type)
        if not handler:
            logger.error(f"No handler found for package type: {package_type}")
            return False
        
        logger.info(f"Using handler {handler.__class__.__name__} for {package_type}")
        
        # Clone
        if not handler.clone(workspace_path, package_config):
            return False
        
        # Configure
        if not handler.configure(workspace_path, package_config):
            logger.warning(f"Configuration failed for {package_type}, continuing...")
        
        # Validate
        if not handler.validate(workspace_path, package_config):
            logger.warning(f"Validation failed for {package_type}, continuing...")
        
        return True

