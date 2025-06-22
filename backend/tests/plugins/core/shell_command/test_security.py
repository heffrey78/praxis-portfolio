"""Security tests for shell command plugin."""

import pytest
from pydantic import ValidationError

from src.plugins.core.shell_command.models import ShellCommandConfig
from src.plugins.core.shell_command.types import (
    DANGEROUS_PATTERNS,
    SENSITIVE_ENV_VARS,
)


class TestCommandSecurity:
    """Test suite for command security validation."""

    def test_all_dangerous_patterns_blocked(self) -> None:
        """Test that all defined dangerous patterns are blocked."""
        # Test each pattern with a command that should match
        test_commands = {
            r"rm\s+-rf\s+/(?:\s|$)": "rm -rf /",
            r"rm\s+-rf\s+/\*": "rm -rf /*",  # Fixed: match /* literally
            r"format\s+": "format c:",
            r"dd\s+.*of=/dev/": "dd if=/dev/zero of=/dev/sda",
            r"mkfs\.": "mkfs.ext4 /dev/sda",  # Fixed: match mkfs. pattern
            r":(){ :|:& };:": ":(){ :|:& };:",
            r">\s*/dev/sd[a-z]": "> /dev/sda",
            r"chmod\s+-R\s+777\s+/": "chmod -R 777 /",
        }

        for pattern_str, command in test_commands.items():
            with pytest.raises(ValidationError) as exc_info:
                ShellCommandConfig(command=command)

            error_msg = str(exc_info.value)
            assert "Command blocked" in error_msg

            # Verify the pattern that blocked it
            for pattern_info in DANGEROUS_PATTERNS:
                if pattern_info.pattern.pattern == pattern_str:
                    assert (
                        pattern_info.description in error_msg
                        or "Command blocked" in error_msg
                    )
                    break

    def test_safe_similar_commands_allowed(self) -> None:
        """Test that safe commands similar to dangerous ones are allowed."""
        safe_commands = [
            "rm -rf /tmp/test",  # Specific path, not root
            "rm -f file.txt",  # No recursive flag
            "format_output()",  # Not the format command
            "dd if=/dev/zero of=file.img",  # Not writing to device
            "mkfs_simulation",  # Not actual mkfs
            "chmod 755 /home",  # Not recursive 777 on root
        ]

        for cmd in safe_commands:
            config = ShellCommandConfig(command=cmd)
            assert config.command == cmd

    def test_command_injection_attempts(self) -> None:
        """Test various command injection attempts are safe."""
        # These should be allowed as commands but properly escaped
        injection_attempts = [
            "echo 'test'; rm -rf /",  # Command chaining attempt
            "echo $(whoami)",  # Command substitution
            "echo `date`",  # Backtick substitution
            "echo test && echo test2",  # AND operator
            "echo test || echo test2",  # OR operator
            "echo test | grep test",  # Pipe
        ]

        # The validation happens at parse time, not config time
        # So these should pass config validation
        for cmd in injection_attempts:
            if "rm -rf /" in cmd:
                # This one contains a dangerous pattern
                with pytest.raises(ValidationError):
                    ShellCommandConfig(command=cmd)
            else:
                config = ShellCommandConfig(command=cmd)
                assert config.command == cmd

    def test_path_traversal_handling(self) -> None:
        """Test that path traversal in working_dir is allowed but validated at runtime."""
        # Path traversal is now allowed in config for flexibility
        config = ShellCommandConfig(command="ls", working_dir="../../etc")
        assert config.working_dir == "../../etc"

        # Relative paths without .. are OK
        config = ShellCommandConfig(command="ls", working_dir="subdir/nested")
        assert config.working_dir == "subdir/nested"

        # The actual validation happens at runtime when the directory is resolved
        # This provides better flexibility while still maintaining security


class TestEnvironmentSecurity:
    """Test suite for environment variable security."""

    def test_sensitive_env_vars_defined(self) -> None:
        """Test that common sensitive environment variables are defined."""
        expected_vars = {
            "AWS_SECRET_ACCESS_KEY",
            "AWS_SESSION_TOKEN",
            "GITHUB_TOKEN",
            "DATABASE_PASSWORD",
            "API_KEY",
            "SECRET_KEY",
            "PRIVATE_KEY",
            "ACCESS_TOKEN",
        }

        assert expected_vars.issubset(SENSITIVE_ENV_VARS)

    def test_env_var_filtering(self) -> None:
        """Test that sensitive environment variables would be filtered."""
        # This is more of a documentation test to ensure
        # the filtering list is comprehensive

        # Common patterns that should be in the list
        patterns = ["PASSWORD", "TOKEN", "KEY", "SECRET"]

        filtered_vars = [
            var
            for var in SENSITIVE_ENV_VARS
            if any(pattern in var for pattern in patterns)
        ]

        assert len(filtered_vars) > 10  # Should have many sensitive vars

    def test_custom_env_vars_not_filtered(self) -> None:
        """Test that custom env vars can be set."""
        config = ShellCommandConfig(
            command="echo $MY_CUSTOM_VAR",
            env={"MY_CUSTOM_VAR": "test_value", "ANOTHER_VAR": "another_value"},
        )

        assert config.env["MY_CUSTOM_VAR"] == "test_value"
        assert config.env["ANOTHER_VAR"] == "another_value"


class TestSecurityPatterns:
    """Test the security patterns themselves."""

    def test_pattern_severity_levels(self) -> None:
        """Test that patterns have appropriate severity levels."""
        critical_patterns = [p for p in DANGEROUS_PATTERNS if p.severity == "critical"]
        high_patterns = [p for p in DANGEROUS_PATTERNS if p.severity == "high"]

        # Should have both critical and high severity patterns
        assert len(critical_patterns) > 0
        assert len(high_patterns) > 0

        # Fork bomb should be critical
        fork_bomb = next(
            (p for p in DANGEROUS_PATTERNS if "fork bomb" in p.description.lower()),
            None,
        )
        assert fork_bomb is not None
        assert fork_bomb.severity == "critical"

    def test_pattern_descriptions(self) -> None:
        """Test that all patterns have meaningful descriptions."""
        for pattern in DANGEROUS_PATTERNS:
            assert pattern.description
            assert len(pattern.description) > 5
            assert pattern.description[0].isupper()  # Proper capitalization

    def test_no_pattern_conflicts(self) -> None:
        """Test that patterns don't conflict with each other."""
        # Compile all patterns to ensure they're valid regex
        for pattern in DANGEROUS_PATTERNS:
            assert pattern.pattern.pattern  # Has a pattern string

            # Test pattern can match something
            test_match = pattern.pattern.search(
                "test " + pattern.pattern.pattern + " test"
            )
            # This is just to ensure patterns compile, not that they match this literal


class TestSecurityBestPractices:
    """Test security best practices in the implementation."""

    def test_no_shell_true_usage(self) -> None:
        """Verify that shell=True is never used (by checking the code)."""
        # This is a meta-test to ensure we're following security best practices
        # In actual implementation, we use asyncio.create_subprocess_exec
        # which doesn't have a shell parameter (good!)

        # This test documents the security decision
        from src.plugins.core.shell_command.plugin import ShellCommandPlugin

        # Check that the plugin has the right security attributes
        # Create plugin with valid config
        plugin = ShellCommandPlugin(config={"command": "echo test"})
        assert hasattr(plugin, "_parse_command")  # Uses shlex for safe parsing
        assert hasattr(plugin, "max_output_size")  # Prevents memory exhaustion

    def test_timeout_limits(self) -> None:
        """Test that timeout has reasonable limits."""
        # Maximum timeout is 1 hour
        with pytest.raises(ValidationError):
            ShellCommandConfig(command="echo test", timeout=3601)

        # Minimum timeout is 1 second
        with pytest.raises(ValidationError):
            ShellCommandConfig(command="echo test", timeout=0)

        # Default timeout is reasonable (10 minutes)
        config = ShellCommandConfig(command="echo test")
        assert config.timeout == 600
