"""Internal types for shell command plugin."""

import re
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Literal, Optional, Set


@dataclass(frozen=True)
class CommandValidationResult:
    """Result of command validation."""

    is_valid: bool
    error_message: Optional[str] = None
    matched_pattern: Optional[str] = None


@dataclass(frozen=True)
class CommandExecutionResult:
    """Result of command execution."""

    stdout: str
    stderr: str
    exit_code: int
    execution_time: float
    timed_out: bool = False
    parsed_data: Optional[Dict[str, Any]] = None


@dataclass
class StreamChunk:
    """A chunk of streaming output."""

    data: str
    stream_type: Literal["stdout", "stderr"]
    timestamp: float


# Type alias for stream callback
StreamCallback = Callable[[StreamChunk], None]


@dataclass(frozen=True)
class DangerousPattern:
    """Dangerous command pattern."""

    pattern: re.Pattern
    description: str
    severity: str  # "critical", "high", "medium"


# Pre-compiled dangerous patterns
DANGEROUS_PATTERNS: List[DangerousPattern] = [
    DangerousPattern(
        pattern=re.compile(r"rm\s+-rf\s+/(?:\s|$)"),
        description="Destructive rm command on root",
        severity="critical",
    ),
    DangerousPattern(
        pattern=re.compile(r"rm\s+-rf\s+/\*"),  # Match /* literally
        description="Destructive rm command with wildcard",
        severity="critical",
    ),
    DangerousPattern(
        pattern=re.compile(r"format\s+"),
        description="Format command detected",
        severity="critical",
    ),
    DangerousPattern(
        pattern=re.compile(r"dd\s+.*of=/dev/"),
        description="DD command writing to device",
        severity="critical",
    ),
    DangerousPattern(
        pattern=re.compile(r"mkfs\."),  # Match mkfs. followed by filesystem type
        description="Filesystem creation command",
        severity="critical",
    ),
    DangerousPattern(
        pattern=re.compile(r":(){ :|:& };:"),
        description="Fork bomb detected",
        severity="critical",
    ),
    DangerousPattern(
        pattern=re.compile(r">\s*/dev/sd[a-z]"),
        description="Direct write to disk device",
        severity="critical",
    ),
    DangerousPattern(
        pattern=re.compile(r"chmod\s+-R\s+777\s+/"),
        description="Dangerous permission change on root",
        severity="high",
    ),
]


# Environment variables to filter out for security
SENSITIVE_ENV_VARS: Set[str] = {
    "AWS_SECRET_ACCESS_KEY",
    "AWS_SESSION_TOKEN",
    "GITHUB_TOKEN",
    "GITLAB_TOKEN",
    "DOCKER_PASSWORD",
    "NPM_TOKEN",
    "PYPI_PASSWORD",
    "DATABASE_PASSWORD",
    "DB_PASSWORD",
    "API_KEY",
    "SECRET_KEY",
    "PRIVATE_KEY",
    "ACCESS_TOKEN",
    "REFRESH_TOKEN",
    "CLIENT_SECRET",
}
