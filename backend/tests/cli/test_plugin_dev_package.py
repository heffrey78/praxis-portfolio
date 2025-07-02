"""Tests for plugin-dev create-package command."""

from unittest.mock import Mock, patch

import pytest
from typer.testing import CliRunner

from src.cli.plugin_dev import app

runner = CliRunner()


@pytest.fixture()
def temp_dir(tmp_path):
    """Create a temporary directory for testing."""
    return tmp_path


class TestCreatePackageCommand:
    """Test the create-package command."""

    def test_create_package_non_interactive(self, temp_dir):
        """Test creating a package in non-interactive mode."""
        result = runner.invoke(
            app,
            [
                "create-package",
                "--name",
                "test-plugin",
                "--type",
                "transform",
                "--path",
                str(temp_dir),
                "--author",
                "Test Author",
                "--email",
                "test@example.com",
                "--github",
                "testuser",
                "--no-interactive",
            ],
        )

        if result.exit_code != 0:
            print(f"Exit code: {result.exit_code}")
            print(f"Output: {result.output}")
            if result.exception:
                print(f"Exception: {result.exception}")
                import traceback

                traceback.print_exception(
                    type(result.exception),
                    result.exception,
                    result.exception.__traceback__,
                )
        assert result.exit_code == 0
        assert (
            "Package 'praxis-plugin-test-plugin' created successfully!" in result.output
        )

        # Check package structure
        package_path = temp_dir / "praxis-plugin-test-plugin"
        assert package_path.exists()

        # Check pyproject.toml
        pyproject_path = package_path / "pyproject.toml"
        assert pyproject_path.exists()
        pyproject_content = pyproject_path.read_text()
        assert 'name = "praxis-plugin-test-plugin"' in pyproject_content
        assert '"test_plugin" = "test_plugin"' in pyproject_content

        # Check source directory
        src_path = package_path / "test_plugin"
        assert src_path.exists()
        assert (src_path / "__init__.py").exists()
        assert (src_path / "plugin.py").exists()
        assert (src_path / "models.py").exists()
        assert (src_path / "types.py").exists()
        assert (src_path / "praxis_plugin.yaml").exists()

        # Check README
        readme_path = package_path / "README.md"
        assert readme_path.exists()
        readme_content = readme_path.read_text()
        assert "# Test Plugin Plugin" in readme_content
        assert "Test Author" in readme_content

        # Check tests directory
        tests_path = package_path / "tests"
        assert tests_path.exists()
        assert (tests_path / "__init__.py").exists()
        assert (tests_path / "test_plugin.py").exists()

        # Check other files
        assert (package_path / ".gitignore").exists()
        assert (package_path / "setup.cfg").exists()

    @patch("src.cli.plugin_dev.questionary.select")
    @patch("src.cli.plugin_dev.Prompt.ask")
    def test_create_package_interactive(self, mock_prompt, mock_select, temp_dir):
        """Test creating a package in interactive mode."""
        # Mock user inputs
        mock_prompt.side_effect = [
            "awesome-plugin",  # plugin name
            "An awesome transform plugin",  # description
            "John Doe",  # author
            "john@example.com",  # email
            "johndoe",  # github username
        ]

        # Mock select choices
        mock_select_instance = Mock()
        mock_select_instance.ask.side_effect = [
            "transform",  # plugin type
            "MIT",  # license
        ]
        mock_select.return_value = mock_select_instance

        result = runner.invoke(app, ["create-package", "--path", str(temp_dir), "-i"])

        assert result.exit_code == 0
        assert (
            "Package 'praxis-plugin-awesome-plugin' created successfully!"
            in result.output
        )

        # Check package was created
        package_path = temp_dir / "praxis-plugin-awesome-plugin"
        assert package_path.exists()

        # Check manifest
        manifest_path = package_path / "awesome_plugin" / "praxis_plugin.yaml"
        assert manifest_path.exists()
        manifest_content = manifest_path.read_text()
        assert "name: awesome-plugin" in manifest_content
        assert "An awesome transform plugin" in manifest_content
        assert "John Doe" in manifest_content

    def test_create_package_invalid_name(self, temp_dir):
        """Test creating a package with invalid name."""
        with patch("src.cli.plugin_dev.Prompt.ask") as mock_prompt:
            # First invalid, then valid
            mock_prompt.side_effect = [
                "Invalid Name!",  # invalid
                "valid-name",  # valid
                "Test plugin",  # description
                "Test Author",  # author
                "test@example.com",  # email
                "testuser",  # github
            ]

            with patch("src.cli.plugin_dev.questionary.select") as mock_select:
                mock_select_instance = Mock()
                mock_select_instance.ask.side_effect = ["transform", "MIT"]
                mock_select.return_value = mock_select_instance

                result = runner.invoke(
                    app, ["create-package", "--path", str(temp_dir), "-i"]
                )

                assert result.exit_code == 0
                assert "Invalid name" in result.output

    def test_create_package_overwrite_cancel(self, temp_dir):
        """Test canceling when package already exists."""
        # Create existing package
        package_path = temp_dir / "praxis-plugin-test-plugin"
        package_path.mkdir()

        with patch("src.cli.plugin_dev.Confirm.ask", return_value=False):
            result = runner.invoke(
                app,
                [
                    "create-package",
                    "--name",
                    "test-plugin",
                    "--type",
                    "transform",
                    "--path",
                    str(temp_dir),
                    "--author",
                    "Test",
                    "--email",
                    "test@example.com",
                    "--no-interactive",
                ],
            )

            assert result.exit_code == 1
            assert "Package creation cancelled" in result.output

    def test_create_package_overwrite_confirm(self, temp_dir):
        """Test overwriting existing package."""
        # Create existing package
        package_path = temp_dir / "praxis-plugin-test-plugin"
        package_path.mkdir()
        (package_path / "old_file.txt").write_text("old content")

        with patch("src.cli.plugin_dev.Confirm.ask", return_value=True):
            result = runner.invoke(
                app,
                [
                    "create-package",
                    "--name",
                    "test-plugin",
                    "--type",
                    "sink",
                    "--path",
                    str(temp_dir),
                    "--author",
                    "Test",
                    "--email",
                    "test@example.com",
                    "--no-interactive",
                ],
            )

            assert result.exit_code == 0
            assert (
                "Package 'praxis-plugin-test-plugin' created successfully!"
                in result.output
            )

            # Old file should be gone
            assert not (package_path / "old_file.txt").exists()
            # New structure should exist
            assert (package_path / "pyproject.toml").exists()

    def test_template_substitution(self, temp_dir):
        """Test that all template variables are properly substituted."""
        result = runner.invoke(
            app,
            [
                "create-package",
                "--name",
                "data-processor",
                "--type",
                "transform",
                "--path",
                str(temp_dir),
                "--author",
                "Jane Smith",
                "--email",
                "jane@smith.com",
                "--github",
                "janesmith",
                "--no-interactive",
            ],
        )

        assert result.exit_code == 0

        package_path = temp_dir / "praxis-plugin-data-processor"

        # Check pyproject.toml substitutions
        pyproject_content = (package_path / "pyproject.toml").read_text()
        assert 'name = "praxis-plugin-data-processor"' in pyproject_content
        assert '"data_processor" = "data_processor"' in pyproject_content
        assert (
            'authors = [{name = "Jane Smith", email = "jane@smith.com"}]'
            in pyproject_content
        )
        assert (
            'Homepage = "https://github.com/janesmith/praxis-plugin-data-processor"'
            in pyproject_content
        )

        # Check plugin.py substitutions
        plugin_content = (package_path / "data_processor" / "plugin.py").read_text()
        assert "class DataProcessorPlugin(PluginBase):" in plugin_content
        assert 'NAME = "data-processor"' in plugin_content

        # Check README substitutions
        readme_content = (package_path / "README.md").read_text()
        assert "# Data Processor Plugin" in readme_content
        assert "Jane Smith <jane@smith.com>" in readme_content
        assert (
            "https://github.com/janesmith/praxis-plugin-data-processor"
            in readme_content
        )
