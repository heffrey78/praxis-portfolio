"""Shell detection and management utilities."""

import os
import platform
import shutil
from typing import List


def detect_shell() -> str:
    """Detect the appropriate shell for the current platform."""
    system = platform.system().lower()

    if system == "windows":
        # On Windows, prefer PowerShell if available
        if shutil.which("pwsh"):  # PowerShell Core
            return "pwsh"
        if shutil.which("powershell"):  # Windows PowerShell
            return "powershell"
        return "cmd"
    # On Unix-like systems, check for available shells
    # Check user's default shell first
    user_shell = os.environ.get("SHELL", "").split("/")[-1]
    if user_shell and shutil.which(user_shell):
        return user_shell

    # Otherwise check for common shells in order of preference
    for shell in ["bash", "zsh", "sh"]:
        if shutil.which(shell):
            return shell

    # Fallback to sh (should always exist on Unix)
    return "sh"


def get_shell_command(shell: str, command: str, shell_args: List[str]) -> List[str]:
    """Get the full shell command with appropriate arguments.

    Args:
        shell: The shell to use
        command: The command to execute
        shell_args: Additional shell arguments

    Returns:
        List of command parts for subprocess
    """
    # Normalize shell name
    shell = shell.lower()

    # Build command based on shell type
    if shell in ["powershell", "pwsh"]:
        # PowerShell
        cmd_parts = [shell]
        if shell_args:
            cmd_parts.extend(shell_args)
        else:
            # Default PowerShell arguments
            cmd_parts.extend(["-NoProfile", "-NonInteractive", "-Command"])
        cmd_parts.append(command)
    elif shell == "cmd":
        # Windows CMD
        cmd_parts = ["cmd"]
        if shell_args:
            cmd_parts.extend(shell_args)
        else:
            cmd_parts.extend(["/c"])
        cmd_parts.append(command)
    else:
        # Unix shells (bash, sh, zsh, etc.)
        cmd_parts = [shell]
        if shell_args:
            cmd_parts.extend(shell_args)
        else:
            cmd_parts.extend(["-c"])
        cmd_parts.append(command)

    return cmd_parts


def validate_shell_command(shell: str, command: str) -> None:
    """Validate shell-specific command safety.

    Args:
        shell: The shell being used
        command: The command to validate

    Raises:
        ValueError: If command contains shell-specific dangerous patterns
    """
    # Shell-specific dangerous patterns
    if shell in ["powershell", "pwsh"]:
        # PowerShell specific dangerous patterns
        dangerous_patterns = [
            ("Invoke-Expression", "Arbitrary code execution"),
            ("iex ", "Arbitrary code execution (alias)"),
            ("-EncodedCommand", "Obfuscated command execution"),
            ("Remove-Item -Recurse -Force /", "Recursive deletion from root"),
        ]
        for pattern, description in dangerous_patterns:
            if pattern in command:
                raise ValueError(f"PowerShell command blocked: {description}")

    elif shell == "cmd":
        # CMD specific dangerous patterns
        dangerous_patterns = [
            ("del /s /q C:\\", "Recursive deletion from root"),
            ("format ", "Disk formatting"),
            ("rd /s /q ", "Recursive directory deletion"),
        ]
        for pattern, description in dangerous_patterns:
            if pattern in command:
                raise ValueError(f"CMD command blocked: {description}")


def shell_supports_pipes(shell: str) -> bool:  # noqa: ARG001
    """Check if the shell supports pipe operators.

    Args:
        shell: The shell name

    Returns:
        True if shell supports pipes
    """
    # All common shells support pipes
    return True


def shell_supports_redirects(shell: str) -> bool:  # noqa: ARG001
    """Check if the shell supports output redirection.

    Args:
        shell: The shell name

    Returns:
        True if shell supports redirects
    """
    # All common shells support redirects
    return True
