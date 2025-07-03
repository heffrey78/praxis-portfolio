"""Tests for @ syntax support in pipeline parameters."""

import json
from unittest.mock import Mock, patch

import pytest
from typer.testing import CliRunner

from src.cli.main import app
from src.cli.pipeline import parse_parameters, process_file_parameters_sync
from src.core.pipeline_params import PipelineParameters


class TestFileSyntaxParsing:
    """Test @ syntax parsing for pipeline parameters."""

    def test_parse_parameters_preserves_at_syntax(self):
        """Test that parse_parameters preserves @ prefix."""
        params = ["dialogue=@dialogue.json", "prompt=@prompt.txt"]
        result, error = parse_parameters(params)

        assert error == ""
        assert result == {"dialogue": "@dialogue.json", "prompt": "@prompt.txt"}

    def test_parse_parameters_with_quotes(self):
        """Test parameter parsing with quotes."""
        params = [
            'dialogue="@dialogue.json"',
            "prompt='@prompt.txt'",
            'text="regular value"',
        ]
        result, error = parse_parameters(params)

        assert error == ""
        assert result == {
            "dialogue": "@dialogue.json",
            "prompt": "@prompt.txt",
            "text": "regular value",
        }

    def test_process_file_parameters_loads_files(self, tmp_path):
        """Test that process_file_parameters loads file contents."""
        # Create test files
        dialogue_file = tmp_path / "dialogue.json"
        dialogue_content = json.dumps(["Hello", "How are you?"])
        dialogue_file.write_text(dialogue_content)

        prompt_file = tmp_path / "prompt.txt"
        prompt_content = "This is a test prompt"
        prompt_file.write_text(prompt_content)

        # Process parameters
        params = {
            "dialogue": f"@{dialogue_file}",
            "prompt": f"@{prompt_file}",
            "regular": "not a file",
        }

        result = process_file_parameters_sync(params)

        assert result["dialogue"] == dialogue_content
        assert result["prompt"] == prompt_content
        assert result["regular"] == "not a file"

    def test_process_file_parameters_validates_dialogue_json(self, tmp_path):
        """Test that dialogue parameter validates JSON."""
        # Create invalid JSON file
        dialogue_file = tmp_path / "dialogue.json"
        dialogue_file.write_text("not valid json")

        params = {"dialogue": f"@{dialogue_file}"}

        with pytest.raises(ValueError, match="Invalid JSON in dialogue file"):
            process_file_parameters_sync(params)

    def test_process_file_parameters_file_not_found(self):
        """Test error handling for non-existent files."""
        params = {"dialogue": "@nonexistent.json"}

        with pytest.raises(ValueError, match="File not found"):
            process_file_parameters_sync(params)

    def test_process_file_parameters_empty_params(self):
        """Test processing empty parameters."""
        result = process_file_parameters_sync({})
        assert result == {}

    def test_process_file_parameters_with_pipeline_params(self, tmp_path):
        """Test processing with PipelineParameters object."""
        # Create test files
        dialogue_file = tmp_path / "dialogue.json"
        dialogue_file.write_text('["response1", "response2"]')

        other_file = tmp_path / "data.txt"
        other_file.write_text("file content")

        # Create PipelineParameters
        params = PipelineParameters.from_cli_params(
            {
                "dialogue": f"@{dialogue_file}",
                "prompt": f"@{other_file}",
                "regular": "not a file",
            }
        )

        # Process parameters
        result = process_file_parameters_sync(params)

        # Check result is also PipelineParameters
        assert isinstance(result, PipelineParameters)
        assert result["dialogue"] == '["response1", "response2"]'
        assert result["prompt"] == "file content"
        assert result["regular"] == "not a file"
        assert result.is_file_parameter("dialogue")
        assert result.is_file_parameter("prompt")
        assert not result.is_file_parameter("regular")


class TestPipelineRunWithFileSyntax:
    """Test pipeline run command with @ syntax."""

    @pytest.fixture()
    def runner(self):
        return CliRunner()

    @pytest.fixture()
    def mock_container(self):
        """Mock the dependency container and related services."""
        with patch("src.cli.pipeline.DependencyContainer") as mock:
            container = Mock()
            mock.return_value = container

            # Mock pipeline registry
            registry = Mock()
            pipeline = Mock()
            pipeline.id = "test_pipeline"
            pipeline.name = "test_pipeline"
            pipeline.description = "Test pipeline"
            pipeline.params = []
            pipeline.steps = []
            registry.get.return_value = pipeline
            registry.get_all.return_value = {"test_pipeline": pipeline}
            container.get_pipeline_registry.return_value = registry

            # Mock other services
            container.get_orchestrator.return_value = Mock()
            container.get_task_manager.return_value = Mock()
            container.get_artifact_manager.return_value = Mock()

            yield container

    def test_pipeline_run_with_file_syntax(self, runner, mock_container, tmp_path):
        """Test running pipeline with @ syntax for file parameters."""
        # Create test file
        dialogue_file = tmp_path / "dialogue.json"
        dialogue_content = json.dumps(["Hello", "Test message"])
        dialogue_file.write_text(dialogue_content)

        # Mock the executor
        with patch("src.cli.pipeline.PipelineExecutor") as mock_executor_class:
            mock_executor = Mock()
            mock_executor.execute.return_value = (True, "")
            mock_executor_class.return_value = mock_executor

            # Run command with @ syntax
            result = runner.invoke(
                app,
                [
                    "pipeline",
                    "run",
                    "test_pipeline",
                    "--param",
                    f"dialogue=@{dialogue_file}",
                    "--no-interactive",
                ],
            )

            # Check that the file was loaded
            assert result.exit_code == 0
            mock_executor.execute.assert_called_once()

            # Get the params passed to execute
            call_args = mock_executor.execute.call_args
            params = call_args[0][1]  # Second argument is params

            # Verify file content was loaded
            assert params["dialogue"] == dialogue_content

    def test_pipeline_run_with_invalid_file(self, runner, mock_container):
        """Test error handling for invalid file path."""
        result = runner.invoke(
            app,
            [
                "pipeline",
                "run",
                "test_pipeline",
                "--param",
                "dialogue=@nonexistent.json",
                "--no-interactive",
            ],
        )

        assert result.exit_code == 1
        assert "File not found" in result.output

    def test_pipeline_help_shows_file_syntax(self, runner):
        """Test that help text mentions @ syntax."""
        result = runner.invoke(app, ["pipeline", "run", "--help"])

        assert result.exit_code == 0
        # Check for @ syntax mention (help text may be wrapped)
        assert "@" in result.output
        assert "dialogue.json" in result.output or "@file" in result.output
