from typing import Dict, Any, List
import json
import logging
import asyncio
from ..plugin_base import PluginBase
from ..context import AVCTContext
from ..openai_client import OpenAIClient

logger = logging.getLogger(__name__)

class ContentOverviewPlugin(PluginBase):
    def __init__(self, openai_client: OpenAIClient):
        self.openai_client = openai_client
        self.logger = logging.getLogger(__name__)

    async def _generate_overview_summary(self, transcript: str) -> str:
        """Generate a high-level overview of the content."""
        prompt = f"""Create a high-level overview of this content that captures its essence in 2-3 paragraphs.
Focus on the main purpose, key themes, and overall significance.

Content:
{transcript}"""

        try:
            response = await self.openai_client.achat(
                messages=[
                    {"role": "system", "content": "You are a precise assistant that creates clear content overviews."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3
            )
            
            if response and "content" in response:
                return response["content"].strip()
            return ""
            
        except Exception as e:
            self.logger.error(f"Failed to generate overview summary: {str(e)}")
            return ""

    async def _generate_key_points(self, transcript: str) -> List[str]:
        """Extract key points from the content."""
        prompt = f"""Extract 5-7 key points that capture the most important aspects of this content.
Each point should be a clear, standalone statement.

Content:
{transcript}"""

        try:
            response = await self.openai_client.achat(
                messages=[
                    {"role": "system", "content": "You are a precise assistant that identifies key points in content."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3
            )
            
            if response and "content" in response:
                # Split into lines and clean up
                points = [p.strip().lstrip('•-*').strip() for p in response["content"].split('\n')]
                # Filter out empty lines
                return [p for p in points if p]
            return []
            
        except Exception as e:
            self.logger.error(f"Failed to generate key points: {str(e)}")
            return []

    async def _generate_key_questions(self, transcript: str) -> List[str]:
        """Generate key questions raised by the content."""
        prompt = f"""Generate 3-5 thought-provoking questions that this content raises or addresses.
Questions should:
- Encourage critical thinking
- Address core concepts
- Highlight important implications

Content:
{transcript}"""

        try:
            response = await self.openai_client.achat(
                messages=[
                    {"role": "system", "content": "You are a precise assistant that generates insightful questions about content."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3
            )
            
            if response and "content" in response:
                # Split into lines and clean up
                questions = [q.strip().lstrip('•-*?').strip() + '?' for q in response["content"].split('\n')]
                # Filter out empty lines
                return [q for q in questions if q and len(q) > 1]
            return []
            
        except Exception as e:
            self.logger.error(f"Failed to generate key questions: {str(e)}")
            return []

    async def run(self, context: AVCTContext) -> None:
        # Get transcript from context
        transcript = context.get("transcript")
        if not transcript:
            raise ValueError("No transcript found")

        # Generate components in parallel
        overview_summary, key_points, key_questions = await asyncio.gather(
            self._generate_overview_summary(transcript),
            self._generate_key_points(transcript),
            self._generate_key_questions(transcript)
        )

        # Create overview structure
        overview_data = {
            "overview": overview_summary,
            "key_points": key_points,
            "key_questions": key_questions
        }

        # Save to context
        context["overview"] = overview_data
        
        # Save artifacts
        context.save_artifact("overview.json", json.dumps(overview_data, indent=2))
        context.save_artifact("overview.txt", f"""Overview:
{overview_summary}

Key Points:
{"".join(f"• {point}\n" for point in key_points)}

Key Questions:
{"".join(f"• {question}\n" for question in key_questions)}""") 