from typing import Dict, Any, List
import json
import logging
import asyncio
from ..plugin_base import PluginBase
from ..context import AVCTContext
from ..openai_client import OpenAIClient

logger = logging.getLogger(__name__)

class ChapterDetectPlugin(PluginBase):
    def __init__(self, openai_client: OpenAIClient):
        self.openai_client = openai_client
        self.logger = logging.getLogger(__name__)

    def _parse_timestamp(self, timestamp: str) -> float:
        """Convert timestamp string to seconds."""
        try:
            # Remove brackets if present
            timestamp = timestamp.strip('[]')
            
            if ":" in timestamp:
                parts = timestamp.split(":")
                if len(parts) == 2:  # MM:SS
                    return int(parts[0]) * 60 + float(parts[1])
                elif len(parts) == 3:  # HH:MM:SS
                    return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
            return float(timestamp)
        except Exception:
            return 0.0

    async def _detect_chapters_in_chunk(self, chunk: str, chunk_index: int, total_chunks: int) -> List[Dict[str, Any]]:
        """Detect chapters in a single transcript chunk."""
        prompt = f"""You are a precise and knowledgeable assistant specializing in detecting logical breaks and transitions in content.

Your task is to analyze this transcribed text segment and identify logical chapter breaks.
The text contains timestamps in the format [HH:MM:SS.NNNNNN] at the start of each line.

Focus on detecting major topic transitions and natural breaks in the content. Look for:
1. Changes in subject matter or topic
2. Transitions between different segments (e.g. "moving on to", "next", "let's talk about")
3. Natural breaks in the flow of discussion
4. Introduction of new topics or themes
5. Shifts in context (e.g. from technical analysis to personal stories)

You MUST return a JSON object with a "chapters" key containing an array of chapter objects.
Each chapter object MUST have:
1. "start": timestamp from the text (e.g. "[0:00:00.640000]")
2. "title": clear, concise chapter title (max 50 chars)
3. "summary": brief chapter summary (1-2 sentences)

Example format:
{{
    "chapters": [
        {{
            "start": "[0:00:00.640000]",
            "title": "Introduction and Overview",
            "summary": "Welcome and introduction to the video topics"
        }},
        {{
            "start": "[0:01:16.940]",
            "title": "Tesla Stock Analysis",
            "summary": "Analysis of Tesla stock performance and price targets"
        }}
    ]
}}

Important:
- Each chapter should be a meaningful segment (typically 1-5 minutes long)
- Chapter titles should be descriptive but concise
- Look for clear topic transitions in the speaker's words
- If unsure about a transition, don't create a chapter break

Here is the text to analyze{' (part ' + str(chunk_index+1) + '/' + str(total_chunks) + ')' if total_chunks > 1 else ''}:

{chunk}"""

        try:
            response = await self.openai_client.achat(
                messages=[
                    {"role": "system", "content": "You are a precise and knowledgeable assistant specializing in detecting logical breaks and transitions in content. You MUST return ONLY valid JSON with NO additional text."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                response_format={"type": "json_object"}
            )
            
            if not response or "content" not in response:
                return []

            # Parse the response
            chapters = json.loads(response["content"])
            
            # Handle both list and dictionary responses
            if isinstance(chapters, dict):
                if "chapters" in chapters:
                    chapters = chapters["chapters"]
                else:
                    # Try to find any array in the response
                    for key, value in chapters.items():
                        if isinstance(value, list):
                            chapters = value
                            break
            
            if not isinstance(chapters, list):
                return []

            # Filter out any chapters without valid timestamps
            valid_chapters = []
            for chapter in chapters:
                if not isinstance(chapter, dict) or not chapter.get("start") or not chapter.get("title"):
                    continue
                # Clean up timestamp format
                timestamp = chapter["start"].strip('[]')
                if not timestamp.endswith('.000000'):
                    # Add microseconds if not present
                    if '.' not in timestamp:
                        timestamp += '.000000'
                    else:
                        # Pad existing microseconds
                        ts, ms = timestamp.split('.')
                        timestamp = f"{ts}.{ms.ljust(6, '0')}"
                chapter["start"] = f"[{timestamp}]"
                valid_chapters.append(chapter)

            return valid_chapters

        except Exception as e:
            self.logger.error(f"Failed to detect chapters in chunk {chunk_index+1}: {str(e)}")
            return []

    async def run(self, context: AVCTContext) -> None:
        # Get transcript from context
        transcript = context.get("transcript")
        if not transcript:
            raise ValueError("No transcript found")

        # Split transcript into chunks for parallel processing
        chunk_size = 4000  # Characters per chunk
        chunks = [transcript[i:i + chunk_size] for i in range(0, len(transcript), chunk_size)]

        # Process chunks in parallel
        tasks = [
            self._detect_chapters_in_chunk(chunk, i, len(chunks))
            for i, chunk in enumerate(chunks)
        ]
        
        chunk_results = await asyncio.gather(*tasks)
        all_chapters = [chapter for chapters in chunk_results for chapter in chapters]

        if not all_chapters:
            raise ValueError("No chapters were detected")

        # Sort chapters by start time and merge close chapters
        all_chapters.sort(key=lambda x: self._parse_timestamp(x["start"]))
        merged_chapters = []
        min_chapter_duration = 60  # Minimum 60 seconds between chapters

        for chapter in all_chapters:
            if not merged_chapters:
                merged_chapters.append(chapter)
                continue
            
            last_chapter = merged_chapters[-1]
            current_start = self._parse_timestamp(chapter["start"])
            last_start = self._parse_timestamp(last_chapter["start"])
            
            if current_start - last_start < min_chapter_duration:
                # Skip this chapter as it's too close to the previous one
                continue
            
            merged_chapters.append(chapter)

        # Process chapters to include text content
        processed_chapters = []
        for i, chapter in enumerate(merged_chapters):
            # Convert start time to decimal
            start_time = self._parse_timestamp(chapter["start"])
            
            # Calculate end time
            end_time = float('inf')
            if i < len(merged_chapters) - 1:
                end_time = self._parse_timestamp(merged_chapters[i + 1]["start"])

            # Extract chapter text
            chapter_text = []
            for line in transcript.split('\n'):
                timestamp_match = line.strip().split(' ')[0] if line.strip() else None
                if timestamp_match and ':' in timestamp_match:
                    try:
                        line_time = self._parse_timestamp(timestamp_match)
                        if start_time <= line_time < end_time:
                            chapter_text.append(' '.join(line.strip().split(' ')[1:]))
                    except:
                        # Include line if timestamp parsing fails
                        if not chapter_text:
                            chapter_text.append(line.strip())
                elif chapter_text:
                    chapter_text.append(line.strip())

            processed_chapter = {
                "start": start_time,
                "end": end_time if end_time != float('inf') else None,
                "title": chapter["title"],
                "summary": chapter["summary"],
                "text": '\n'.join(filter(None, chapter_text))
            }
            processed_chapters.append(processed_chapter)

        # Save to context
        context["chapters"] = processed_chapters
        
        # Save artifacts
        context.save_artifact("chapters.json", json.dumps(processed_chapters, indent=2))
        
        # Generate and save chapter summaries
        chapter_summaries = [
            {
                "title": chapter["title"],
                "summary": chapter["summary"],
                "start_time": chapter["start"],
                "end_time": chapter["end"]
            }
            for chapter in processed_chapters
        ]
        context.save_artifact("chapter_summaries.json", json.dumps(chapter_summaries, indent=2)) 