- externalize the plugin system (nearly done)
- documentation site
- potentially move agents agents to external services rather than plugins, with a single agent plugin that would talk to the external services
- suspend and resume
- rip out agno in favor of OpenAI's agentic framework
      - how do we handle vector databases in this case?
- rip out vector store manager and where it's used in chat_service.py
- Automatic generating documentation

Complete, but needs to be merged:
- enhanced control flow