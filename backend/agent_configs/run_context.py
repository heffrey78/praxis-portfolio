# Stub for the `agents.run_context` module that is referenced by the backend
# services when integrating with the original *agents* package.  Only the
# surface required by `PluginToolAdapter` is implemented.


class RunContextWrapper:  # noqa: D101 – stub
    def __init__(self, *args, **kwargs):  # noqa: D401, ANN001, ANN002
        pass


__all__ = ["RunContextWrapper"]
