from typing import Any, Dict, Optional
from src.core.context import PipelineContext
from src.plugins.plugin_base import PluginBase
import logging

class TogglePluginMixin(PluginBase):
    """Base class for plugins that support feature toggles.
    
    This class provides standard methods for handling feature toggles in plugins.
    Plugins using this class should:
    1. Define a class variable TOGGLE_NAME specifying which toggle controls this plugin
    2. Implement _run_enabled() for the actual plugin logic
    3. Implement _get_disabled_value() to return the appropriate "empty" value
    """
    
    TOGGLE_NAME: str  # The name of the toggle that controls this plugin
    logger = logging.getLogger(__name__)
    
    def get_toggle_state(self, context: PipelineContext) -> bool:
        """Get the state of this plugin's toggle from the context.
        
        Args:
            context: The pipeline context containing toggle flags
            
        Returns:
            bool: True if the plugin is enabled, False if disabled
        """
        if not hasattr(self, "TOGGLE_NAME"):
            raise NotImplementedError(
                f"Plugin {self.__class__.__name__} must define TOGGLE_NAME"
            )
        return context.get(self.TOGGLE_NAME, True)  # Default to enabled
    
    async def run(self, context: PipelineContext) -> None:
        """Run the plugin, respecting the toggle state.
        
        If the plugin is toggled off, sets the disabled value in the context.
        If enabled, runs the plugin's actual implementation.
        
        Args:
            context: The pipeline context
        """
        self.validate_requirements(context)
        
        if not self.get_toggle_state(context):
            self.logger.info(f"Skipping {self.__class__.__name__} (toggled off)")
            disabled_value = self._get_disabled_value()
            for output in self.outputs:
                context[output] = disabled_value
            return
            
        await self._run_enabled(context)
    
    async def _run_enabled(self, context: PipelineContext) -> None:
        """Implement the plugin's actual functionality when enabled.
        
        Args:
            context: The pipeline context
        """
        raise NotImplementedError(
            f"Plugin {self.__class__.__name__} must implement _run_enabled"
        )
    
    def _get_disabled_value(self) -> Any:
        """Return the value to use when the plugin is disabled.
        
        Returns:
            The "empty" or "disabled" value appropriate for this plugin's output
        """
        raise NotImplementedError(
            f"Plugin {self.__class__.__name__} must implement _get_disabled_value"
        ) 