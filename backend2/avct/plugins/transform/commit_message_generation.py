import json
import logging
from avct.plugins.plugin_base import PluginBase
from avct.core.context import AVCTContext

logger = logging.getLogger(__name__)

class CommitMessageGenerationPlugin(PluginBase):
    requirements = ["git_diff"]
    outputs = ["commit_message"]
    INPUT_TYPES = {"git_diff"}
    OUTPUT_TYPES = {"commit_message"}
    TYPE_DESCRIPTIONS = {
        "git_diff": "The diff of the staged changes in the git repository.",
        "commit_message": "The generated commit message based on the git diff."
    }

    async def run(self, context: AVCTContext) -> None:
        self.validate_requirements(context)
        git_diff = context["git_diff"]

        # Split the git diff into chunks
        chunks = self.chunk_git_diff(git_diff)

        # Generate commit messages for each chunk
        commit_messages = []
        for chunk in chunks:
            messages = [
                {"role": "system", "content": "You are a helpful assistant."},
                {"role": "user", "content": f"Generate a commit message for the following git diff:\n{chunk}"}
            ]
            response = await self.openai_client.chat(messages)
            # Extract content from response, handling both string and dict formats
            commit_message = response.get('content', '') if isinstance(response, dict) else response
            if not commit_message and isinstance(response, dict):
                # Try to get content from nested structure
                commit_message = response.get('role') == 'assistant' and response.get('content', '')
            commit_messages.append(commit_message)
        
        # If we only have one chunk, use its message directly
        if len(commit_messages) == 1:
            final_commit_message = commit_messages[0]
        else:
            # Combine commit messages into a final message
            final_commit_message = await self.combine_commit_messages(commit_messages)
        
        context["commit_message"] = final_commit_message
        # Log the final commit message
        print("Generated Commit Message:\n", final_commit_message)

        # Save the commit message as an artifact
        await context.save_artifact(
            "commit_message.json",
            json.dumps({"commit_message": final_commit_message}, indent=2)
        )

    def chunk_git_diff(self, git_diff: str) -> list:
        # Implement a simple chunking strategy
        # This is a placeholder implementation; adjust as needed
        max_chunk_size = 8000  # Adjust based on token limit
        lines = git_diff.splitlines()
        chunks = []
        current_chunk = []

        for line in lines:
            if len("\n".join(current_chunk + [line])) > max_chunk_size:
                chunks.append("\n".join(current_chunk))
                current_chunk = [line]
            else:
                current_chunk.append(line)

        if current_chunk:
            chunks.append("\n".join(current_chunk))

        return chunks

    async def combine_commit_messages(self, commit_messages: list) -> str:
        if not commit_messages:
            return ""
            
        # Create a prompt for combining messages
        messages = [
            {
                "role": "system",
                "content": "Combine these commit message drafts into one coherent, professional, concise commit message:"
            },
            {
                "role": "user",
                "content": "\n".join(commit_messages)
            }
        ]
        
        try:
            response = await self.openai_client.chat(messages)
            # Extract content from response, handling both string and dict formats
            if isinstance(response, dict):
                if response.get('role') == 'assistant':
                    return response.get('content', '')
                return response.get('content', '')
            return response
        except Exception as e:
            logger.error(f"Failed to combine commit messages: {str(e)}")
            # Fallback to simple concatenation
            return "\n\n".join(commit_messages)

