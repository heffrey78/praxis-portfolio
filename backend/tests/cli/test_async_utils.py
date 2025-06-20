"""Utilities for testing async Typer commands."""

import asyncio
from typing import List, Optional

from click.testing import Result
from typer import Typer
from typer.testing import CliRunner as BaseCliRunner


class AsyncCliRunner(BaseCliRunner):
    """Extended CliRunner that properly handles async commands."""

    def invoke(
        self,
        app: Typer,
        args: Optional[List[str]] = None,
        catch_exceptions: bool = True,
        **kwargs,
    ) -> Result:
        """Invoke a CLI command, handling async commands properly."""
        # Create an event loop for the test
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        try:
            # Use the parent class invoke method
            result = super().invoke(
                app, args, catch_exceptions=catch_exceptions, **kwargs
            )

            # If there are pending tasks, run them
            pending = asyncio.all_tasks(loop)
            if pending:
                loop.run_until_complete(asyncio.gather(*pending))

            return result
        finally:
            # Clean up the event loop
            try:
                # Cancel any remaining tasks
                pending = asyncio.all_tasks(loop)
                for task in pending:
                    task.cancel()

                # Run the loop briefly to allow cancellations to process
                if pending:
                    loop.run_until_complete(
                        asyncio.gather(*pending, return_exceptions=True)
                    )

            finally:
                loop.close()
                asyncio.set_event_loop(None)
