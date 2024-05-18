"""
Progress Tracking and Reporting System
Tracks provisioning progress, generates reports, and manages state
"""

import json
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any
from enum import Enum
from dataclasses import dataclass, asdict, field
import logging

logger = logging.getLogger(__name__)


class StepStatus(Enum):
    """Status of a provisioning step"""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"
    RETRYING = "retrying"


@dataclass
class StepResult:
    """Result of a provisioning step"""
    step_name: str
    status: StepStatus
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    duration: Optional[float] = None
    error_message: Optional[str] = None
    retry_count: int = 0
    output: Optional[str] = None
    
    def __post_init__(self):
        if self.start_time and self.end_time:
            self.duration = self.end_time - self.start_time


@dataclass
class ProvisioningSession:
    """Complete provisioning session data"""
    session_id: str
    robot_name: str
    host: str
    start_time: float
    end_time: Optional[float] = None
    status: str = "in_progress"
    steps: List[StepResult] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    summary: Dict[str, Any] = field(default_factory=dict)
    
    def get_duration(self) -> Optional[float]:
        """Get total session duration"""
        if self.end_time:
            return self.end_time - self.start_time
        return time.time() - self.start_time
    
    def get_success_rate(self) -> float:
        """Calculate success rate of steps"""
        if not self.steps:
            return 0.0
        completed = sum(1 for s in self.steps if s.status == StepStatus.COMPLETED)
        return completed / len(self.steps)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return {
            'session_id': self.session_id,
            'robot_name': self.robot_name,
            'host': self.host,
            'start_time': self.start_time,
            'end_time': self.end_time,
            'duration': self.get_duration(),
            'status': self.status,
            'success_rate': self.get_success_rate(),
            'steps': [
                {
                    'step_name': s.step_name,
                    'status': s.status.value,
                    'duration': s.duration,
                    'retry_count': s.retry_count,
                    'error_message': s.error_message
                }
                for s in self.steps
            ],
            'errors': self.errors,
            'warnings': self.warnings,
            'summary': self.summary
        }


class ProgressTracker:
    """Tracks provisioning progress and generates reports"""
    
    def __init__(self, report_file: Optional[str] = None):
        """
        Initialize ProgressTracker
        
        Args:
            report_file: Path to save JSON report file
        """
        self.report_file = report_file
        self.sessions: Dict[str, ProvisioningSession] = {}
        self.current_session: Optional[ProvisioningSession] = None
    
    def start_session(self, robot_name: str, host: str) -> str:
        """
        Start a new provisioning session
        
        Args:
            robot_name: Name of the robot
            host: Host address
            
        Returns:
            Session ID
        """
        session_id = f"{robot_name}_{int(time.time())}"
        session = ProvisioningSession(
            session_id=session_id,
            robot_name=robot_name,
            host=host,
            start_time=time.time()
        )
        self.sessions[session_id] = session
        self.current_session = session
        logger.info(f"Started provisioning session: {session_id}")
        return session_id
    
    def end_session(self, session_id: Optional[str] = None, success: bool = True):
        """
        End a provisioning session
        
        Args:
            session_id: Session ID (uses current if None)
            success: Whether session was successful
        """
        session = self.current_session if session_id is None else self.sessions.get(session_id)
        if not session:
            logger.warning("No session to end")
            return
        
        session.end_time = time.time()
        session.status = "completed" if success else "failed"
        
        # Generate summary
        session.summary = {
            'total_steps': len(session.steps),
            'completed_steps': sum(1 for s in session.steps if s.status == StepStatus.COMPLETED),
            'failed_steps': sum(1 for s in session.steps if s.status == StepStatus.FAILED),
            'skipped_steps': sum(1 for s in session.steps if s.status == StepStatus.SKIPPED),
            'total_duration': session.get_duration(),
            'success_rate': session.get_success_rate()
        }
        
        logger.info(f"Ended session {session.session_id}: {session.status}")
        
        if self.report_file:
            self.save_report()
    
    def start_step(self, step_name: str, session_id: Optional[str] = None) -> StepResult:
        """
        Start tracking a step
        
        Args:
            step_name: Name of the step
            session_id: Session ID (uses current if None)
            
        Returns:
            StepResult object
        """
        session = self.current_session if session_id is None else self.sessions.get(session_id)
        if not session:
            logger.warning("No active session")
            return StepResult(step_name=step_name, status=StepStatus.PENDING)
        
        step = StepResult(
            step_name=step_name,
            status=StepStatus.IN_PROGRESS,
            start_time=time.time()
        )
        session.steps.append(step)
        logger.info(f"Started step: {step_name}")
        return step
    
    def complete_step(self, step_name: str, output: Optional[str] = None, 
                     session_id: Optional[str] = None):
        """
        Mark a step as completed
        
        Args:
            step_name: Name of the step
            output: Optional output from step
            session_id: Session ID (uses current if None)
        """
        session = self.current_session if session_id is None else self.sessions.get(session_id)
        if not session:
            return
        
        step = self._find_step(step_name, session)
        if step:
            step.status = StepStatus.COMPLETED
            step.end_time = time.time()
            step.duration = step.end_time - step.start_time
            step.output = output
            logger.info(f"Completed step: {step_name} (took {step.duration:.2f}s)")
    
    def fail_step(self, step_name: str, error_message: str, 
                 session_id: Optional[str] = None):
        """
        Mark a step as failed
        
        Args:
            step_name: Name of the step
            error_message: Error message
            session_id: Session ID (uses current if None)
        """
        session = self.current_session if session_id is None else self.sessions.get(session_id)
        if not session:
            return
        
        step = self._find_step(step_name, session)
        if step:
            step.status = StepStatus.FAILED
            step.end_time = time.time()
            step.duration = step.end_time - step.start_time
            step.error_message = error_message
            session.errors.append(f"{step_name}: {error_message}")
            logger.error(f"Failed step: {step_name} - {error_message}")
    
    def skip_step(self, step_name: str, reason: Optional[str] = None,
                 session_id: Optional[str] = None):
        """
        Mark a step as skipped
        
        Args:
            step_name: Name of the step
            reason: Reason for skipping
            session_id: Session ID (uses current if None)
        """
        session = self.current_session if session_id is None else self.sessions.get(session_id)
        if not session:
            return
        
        step = self._find_step(step_name, session)
        if step:
            step.status = StepStatus.SKIPPED
            step.end_time = time.time()
            if reason:
                step.error_message = f"Skipped: {reason}"
            logger.info(f"Skipped step: {step_name} - {reason or 'No reason provided'}")
    
    def retry_step(self, step_name: str, session_id: Optional[str] = None):
        """
        Mark a step for retry
        
        Args:
            step_name: Name of the step
            session_id: Session ID (uses current if None)
        """
        session = self.current_session if session_id is None else self.sessions.get(session_id)
        if not session:
            return
        
        step = self._find_step(step_name, session)
        if step:
            step.status = StepStatus.RETRYING
            step.retry_count += 1
            logger.info(f"Retrying step: {step_name} (attempt {step.retry_count})")
    
    def add_warning(self, warning: str, session_id: Optional[str] = None):
        """Add a warning to the session"""
        session = self.current_session if session_id is None else self.sessions.get(session_id)
        if session:
            session.warnings.append(warning)
            logger.warning(warning)
    
    def _find_step(self, step_name: str, session: ProvisioningSession) -> Optional[StepResult]:
        """Find a step by name in a session"""
        for step in reversed(session.steps):
            if step.step_name == step_name:
                return step
        return None
    
    def save_report(self):
        """Save report to JSON file"""
        if not self.report_file:
            return
        
        report_data = {
            'generated_at': datetime.now().isoformat(),
            'sessions': [s.to_dict() for s in self.sessions.values()]
        }
        
        report_path = Path(self.report_file)
        report_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(report_path, 'w') as f:
            json.dump(report_data, f, indent=2)
        
        logger.info(f"Saved report to {self.report_file}")
    
    def get_progress_summary(self, session_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Get progress summary for a session
        
        Args:
            session_id: Session ID (uses current if None)
            
        Returns:
            Dictionary with progress summary
        """
        session = self.current_session if session_id is None else self.sessions.get(session_id)
        if not session:
            return {}
        
        return {
            'session_id': session.session_id,
            'robot_name': session.robot_name,
            'status': session.status,
            'progress': f"{len([s for s in session.steps if s.status == StepStatus.COMPLETED])}/{len(session.steps)}",
            'success_rate': f"{session.get_success_rate() * 100:.1f}%",
            'duration': f"{session.get_duration():.2f}s" if session.get_duration() else "N/A",
            'current_step': session.steps[-1].step_name if session.steps else "None"
        }
    
    def print_progress_bar(self, session_id: Optional[str] = None):
        """Print a progress bar for the current session"""
        session = self.current_session if session_id is None else self.sessions.get(session_id)
        if not session or not session.steps:
            return
        
        completed = sum(1 for s in session.steps if s.status == StepStatus.COMPLETED)
        total = len(session.steps)
        percentage = (completed / total * 100) if total > 0 else 0
        
        bar_length = 40
        filled = int(bar_length * completed / total) if total > 0 else 0
        bar = '=' * filled + '-' * (bar_length - filled)
        
        print(f"\r[{bar}] {percentage:.1f}% ({completed}/{total})", end='', flush=True)

