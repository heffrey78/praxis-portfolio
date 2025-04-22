import json
import logging
from ..plugin_base import PluginBase
from src.core.context import PipelineContext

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

    async def run(self, context: PipelineContext) -> None:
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
            response = await self.chat(context, messages)
            commit_message = response if isinstance(response, str) else response.get('content', '')
            commit_messages.append(commit_message)

        # If we only have one message, use it directly
        # Otherwise combine the messages
        if len(commit_messages) == 1:
            final_commit_message = commit_messages[0]
        else:
            final_commit_message = await self.combine_commit_messages(commit_messages, context)
        
        context["commit_message"] = final_commit_message
        # Log the final commit message
        print("Generated Commit Message:\n", final_commit_message)

        # Store in context
        context["commit_message"] = final_commit_message

        # Save the commit message as an artifact
        await context.save_artifact(
            "commit_message.json",
            json.dumps({"commit_message": final_commit_message}, indent=2)
        )

        # Save commit message as artifact
        await context.save_artifact(
            "commit_message.txt",
            final_commit_message,
            subdir="text"
        )

        logger.info(f"Generated commit message: {final_commit_message}")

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

    async def combine_commit_messages(self, commit_messages: list, context: PipelineContext) -> str:
        # Extract content from each commit message dictionary
        commit_texts = [message['content'] if isinstance(message, dict) else message for message in commit_messages]

        commit_examples = """feat(dag): add dynamic node validation for cyclic dependencies

        fix(executor): resolve race condition in parallel task scheduling

        refactor(pipeline): extract media ingestion logic into separate service

        perf(scheduler): optimize task queue memory usage for large DAGs

        chore(deps): update langchain and transformers dependencies"""
        
        # Create a prompt for combining messages
        messages = [
            {
                "role": "system",
                "content": f"Using the following examples: {commit_examples}, \nCombine the user provided commit message drafts. Return ONLY one terse commit message, maximum 70 characters per line. Follow Conventional commits standards. Provide only the commit message."
            },
            {
                "role": "user",
                "content": "\n".join(commit_texts)
            }
        ]
        
        try:
            response = await self.chat(context, messages)
            return response if isinstance(response, str) else response.get('content', '').strip()
        except Exception as e:
            logger.error(f"Failed to combine commit messages: {str(e)}")
            # Fallback to simple concatenation
            return "\n\n".join(commit_texts)