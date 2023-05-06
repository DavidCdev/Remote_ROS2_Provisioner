"""
Retry Handler with Exponential Backoff
Handles retries for failed operations with configurable strategies
"""

import time
import logging
from typing import Callable, Optional, Any, TypeVar, Tuple
from functools import wraps
from enum import Enum

logger = logging.getLogger(__name__)

T = TypeVar('T')


class RetryStrategy(Enum):
    """Retry strategies"""
    FIXED = "fixed"  # Fixed delay between retries
    EXPONENTIAL = "exponential"  # Exponential backoff
    LINEAR = "linear"  # Linear increase


class RetryHandler:
    """Handles retries with configurable strategies"""
    
    def __init__(self, max_attempts: int = 3, initial_delay: float = 1.0,
                 max_delay: float = 60.0, strategy: RetryStrategy = RetryStrategy.EXPONENTIAL,
                 retryable_exceptions: Optional[tuple] = None):
        """
        Initialize RetryHandler
        
        Args:
            max_attempts: Maximum number of retry attempts
            initial_delay: Initial delay in seconds
            max_delay: Maximum delay in seconds
            strategy: Retry strategy to use
            retryable_exceptions: Tuple of exceptions that should trigger retry
        """
        self.max_attempts = max_attempts
        self.initial_delay = initial_delay
        self.max_delay = max_delay
        self.strategy = strategy
        self.retryable_exceptions = retryable_exceptions or (Exception,)
    
    def calculate_delay(self, attempt: int) -> float:
        """
        Calculate delay for retry attempt
        
        Args:
            attempt: Current attempt number (0-indexed)
            
        Returns:
            Delay in seconds
        """
        if self.strategy == RetryStrategy.FIXED:
            return self.initial_delay
        elif self.strategy == RetryStrategy.LINEAR:
            delay = self.initial_delay * (attempt + 1)
        elif self.strategy == RetryStrategy.EXPONENTIAL:
            delay = self.initial_delay * (2 ** attempt)
        else:
            delay = self.initial_delay
        
        return min(delay, self.max_delay)
    
    def retry(self, func: Callable[[], T], *args, **kwargs) -> Tuple[T, bool, int]:
        """
        Execute function with retry logic
        
        Args:
            func: Function to execute
            *args: Positional arguments for function
            **kwargs: Keyword arguments for function
            
        Returns:
            Tuple of (result, success, attempts)
        """
        last_exception = None
        
        for attempt in range(self.max_attempts):
            try:
                result = func(*args, **kwargs)
                if attempt > 0:
                    logger.info(f"Function {func.__name__} succeeded on attempt {attempt + 1}")
                return result, True, attempt + 1
                
            except self.retryable_exceptions as e:
                last_exception = e
                if attempt < self.max_attempts - 1:
                    delay = self.calculate_delay(attempt)
                    logger.warning(
                        f"Attempt {attempt + 1}/{self.max_attempts} failed for {func.__name__}: {e}. "
                        f"Retrying in {delay:.2f}s..."
                    )
                    time.sleep(delay)
                else:
                    logger.error(f"All {self.max_attempts} attempts failed for {func.__name__}")
        
        return None, False, self.max_attempts
    
    def retry_decorator(self, func: Optional[Callable] = None, **kwargs):
        """
        Decorator for automatic retry
        
        Usage:
            @retry_handler.retry_decorator(max_attempts=5)
            def my_function():
                ...
        """
        def decorator(f: Callable) -> Callable:
            @wraps(f)
            def wrapper(*args, **wrapper_kwargs):
                handler = RetryHandler(**kwargs) if kwargs else self
                result, success, attempts = handler.retry(f, *args, **wrapper_kwargs)
                if not success:
                    raise last_exception
                return result
            return wrapper
        
        if func is None:
            return decorator
        else:
            return decorator(func)


def retry_on_failure(max_attempts: int = 3, delay: float = 1.0,
                    strategy: RetryStrategy = RetryStrategy.EXPONENTIAL,
                    retryable_exceptions: Optional[tuple] = None):
    """
    Decorator for retrying failed functions
    
    Args:
        max_attempts: Maximum retry attempts
        delay: Initial delay
        strategy: Retry strategy
        retryable_exceptions: Exceptions that trigger retry
    """
    handler = RetryHandler(
        max_attempts=max_attempts,
        initial_delay=delay,
        strategy=strategy,
        retryable_exceptions=retryable_exceptions
    )
    return handler.retry_decorator
