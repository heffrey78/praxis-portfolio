"""
Tests for json-path-extractor plugin using the testing framework.
"""
import pytest
from src.testing.plugin_test_framework import PluginTestCase, PluginTestFixtures
from ..plugin import JSONPathExtractorPlugin


class TestJSONPathExtractorPlugin(PluginTestCase):
    """Test suite for json-path-extractor."""

    @pytest.fixture()
    def plugin(self):
        """Create plugin instance."""
        return JSONPathExtractorPlugin()

    @pytest.fixture()
    def test_data(self):
        """Provide test data."""
        return {
            "input": {
                "data": {
                    "users": [
                        {"id": 1, "name": "Alice", "age": 30},
                        {"id": 2, "name": "Bob", "age": 25},
                    ],
                    "total": 2,
                    "metadata": {
                        "version": "1.0",
                        "timestamp": "2024-01-01T00:00:00Z"
                    }
                }
            }
        }

    @pytest.mark.asyncio()
    async def test_basic_extraction(self, plugin, test_data):
        """Test basic JSON path extraction."""
        config = {
            "paths": {
                "user_names": "$.users[*].name",
                "total_users": "$.total",
                "version": "$.metadata.version"
            }
        }

        result = await self.run_plugin(plugin, test_data, config)

        # Assert output is valid
        self.assert_output_schema(result, plugin.OutputModel)

        # Check extracted values
        assert result.extracted["user_names"] == ["Alice", "Bob"]
        assert result.extracted["total_users"] == 2
        assert result.extracted["version"] == "1.0"

    @pytest.mark.asyncio()
    async def test_missing_path_handling(self, plugin, test_data):
        """Test handling of missing paths."""
        config = {
            "paths": {
                "existing": "$.total",
                "missing": "$.nonexistent.path"
            },
            "ignore_missing": True
        }

        result = await self.run_plugin(plugin, test_data, config)

        assert result.extracted["existing"] == 2
        assert "missing" not in result.extracted or result.extracted["missing"] is None

    @pytest.mark.asyncio()
    async def test_error_on_missing_path(self, plugin, test_data):
        """Test error when missing paths are not ignored."""
        config = {
            "paths": {
                "missing": "$.nonexistent.path"
            },
            "ignore_missing": False
        }

        with pytest.raises(Exception):
            await self.run_plugin(plugin, test_data, config)

    @pytest.mark.asyncio()
    async def test_complex_path_extraction(self, plugin, test_data):
        """Test complex JSON path expressions."""
        config = {
            "paths": {
                "adult_users": "$.users[?(@.age >= 30)].name",
                "first_user": "$.users[0]",
                "user_ages": "$.users[*].age"
            }
        }

        result = await self.run_plugin(plugin, test_data, config)

        assert result.extracted["adult_users"] == ["Alice"]
        assert result.extracted["first_user"]["name"] == "Alice"
        assert result.extracted["user_ages"] == [30, 25]

    @pytest.mark.benchmark
    async def test_performance(self, plugin):
        """Test plugin performance with large dataset."""
        # Create large test data
        large_data = {
            "input": {
                "data": {
                    "users": [
                        {"id": i, "name": f"User{i}", "age": 20 + i % 50}
                        for i in range(1000)
                    ]
                }
            }
        }

        config = {
            "paths": {
                "all_names": "$.users[*].name",
                "adult_count": "$.users[?(@.age >= 30)].id"
            }
        }

        from src.testing.plugin_test_framework import PluginPerformanceTester

        tester = PluginPerformanceTester(plugin)
        plugin_with_config = plugin.__class__(config)
        tester.plugin = plugin_with_config
        
        results = await tester.benchmark(large_data, iterations=10)

        # Assert performance requirements
        assert results["mean"] < 0.5  # 500ms max for large dataset
        print(f"Performance: mean={results['mean']:.3f}s, min={results['min']:.3f}s, max={results['max']:.3f}s")