from typing import Dict, Any, List
import json
import logging
import asyncio
from ..plugin_base import PluginBase
from ..context import AVCTContext
from ..openai_client import OpenAIClient

logger = logging.getLogger(__name__)

class ContentSummarizePlugin(PluginBase):
    def __init__(self, openai_client: OpenAIClient):
        self.openai_client = openai_client
        self.logger = logging.getLogger(__name__)

    async def _generate_summary(self, transcript: str) -> str:
        """Generate a concise summary of the transcript."""
        prompt = f"""Analyze this transcript and provide a clear, concise summary that captures the main points and key takeaways.
Focus on the most important information and maintain a neutral, informative tone.

Transcript:
{transcript}"""

        try:
            response = await self.openai_client.achat(
                messages=[
                    {"role": "system", "content": "You are a precise and knowledgeable assistant specializing in content summarization."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3
            )
            
            if response and "content" in response:
                return response["content"].strip()
            return ""
            
        except Exception as e:
            self.logger.error(f"Failed to generate summary: {str(e)}")
            return ""

    async def _generate_key_points(self, transcript: str) -> List[str]:
        """Extract key points from the transcript."""
        prompt = f"""Analyze this transcript and extract the most important key points.
Each key point should be a clear, standalone statement that captures a significant idea or fact.
Limit to 5-7 key points.

Transcript:
{transcript}"""

        try:
            response = await self.openai_client.achat(
                messages=[
                    {"role": "system", "content": "You are a precise assistant that extracts key points from content."},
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

    async def _generate_themes(self, transcript: str) -> List[Dict[str, Any]]:
        """Identify main themes in the transcript."""
        prompt = f"""Analyze this transcript and identify the main themes or topics discussed.
For each theme, provide:
1. A short title (2-3 words)
2. A brief description (1-2 sentences)
3. Key terms or concepts associated with this theme

Limit to 3-5 main themes.
Format as JSON array.

Transcript:
{transcript}"""

        try:
            response = await self.openai_client.achat(
                messages=[
                    {"role": "system", "content": "You are a precise assistant that identifies themes in content. Return only valid JSON."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                response_format={"type": "json_object"}
            )
            
            if response and "content" in response:
                try:
                    themes = json.loads(response["content"])
                    if isinstance(themes, dict) and "themes" in themes:
                        return themes["themes"]
                    elif isinstance(themes, list):
                        return themes
                    return []
                except json.JSONDecodeError:
                    return []
            return []
            
        except Exception as e:
            self.logger.error(f"Failed to generate themes: {str(e)}")
            return []

    async def run(self, context: AVCTContext) -> None:
        # Get transcript from context
        transcript = context.get("transcript")
        if not transcript:
            raise ValueError("No transcript found")

        # Generate components in parallel
        summary, key_points, themes = await asyncio.gather(
            self._generate_summary(transcript),
            self._generate_key_points(transcript),
            self._generate_themes(transcript)
        )

        # Create summary structure
        summary_data = {
            "summary": summary,
            "key_points": key_points,
            "themes": themes
        }

        # Save to context
        context["summary"] = summary_data
        
        # Save artifacts
        context.save_artifact("summary.json", json.dumps(summary_data, indent=2))
        context.save_artifact("summary.txt", f"""Summary:
{summary}

Key Points:
{"".join(f"• {point}\n" for point in key_points)}

Main Themes:
{"".join(f"• {theme['title']}: {theme['description']}\n" for theme in themes)}""")
