import logging
from ..plugin_base import PluginBase
from avct.core.context import AVCTContext

logger = logging.getLogger(__name__)

COMMIT_MESSAGE_TEMPLATE = """# Write your commit message above this line
# Lines starting with '#' will be ignored
#
# Guidelines for a good commit message:
# 1. Start with a short summary (50 chars or less)
# 2. Follow with a blank line
# 3. Add detailed description if needed
# 4. Use present tense ("Add feature" not "Added feature")
#
# Changes to be committed:
# {diff_summary}
"""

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

        # Format the commit message with template
        diff_summary = self._generate_diff_summary(git_diff)
        formatted_message = final_commit_message + "\n\n" + COMMIT_MESSAGE_TEMPLATE.format(
            diff_summary=diff_summary
        )
        
        # Store in context
        context["commit_message"] = formatted_message

    def _generate_diff_summary(self, git_diff: str) -> str:
        """Generate a summary of the git diff for the commit template."""
        summary_lines = []
        for line in git_diff.splitlines():
            if line.startswith('diff --git'):
                # Extract file name from diff --git a/path/to/file b/path/to/file
                file_path = line.split()[-1].lstrip('b/')
                summary_lines.append(f"#     {file_path}")
        return "\n".join(summary_lines)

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

    async def combine_commit_messages(self, commit_messages: list, context: AVCTContext) -> str:
        # Extract content from each commit message dictionary
        commit_texts = [message['content'] if isinstance(message, dict) else message for message in commit_messages]
        
        # Create a prompt for combining messages
        messages = [
            {
                "role": "system",
                "content": "Combine these commit message drafts into one coherent, professional, concise commit message:"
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
