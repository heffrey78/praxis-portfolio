"""Content summarization processor using pipeline pattern."""
from typing import List, Dict, Any, Optional
from abc import ABC, abstractmethod
from dataclasses import dataclass
import os
import json
import logging
from datetime import timedelta
import tiktoken
from avct.core.ai_client import AIClient
from avct.core.processing_options import ProcessingOptions
from avct.core.video_segment import VideoSegment
from avct.core.analysis_types import AnalysisTypes
from avct.core.pipeline import PipelineContext, PipelineStage
from pathlib import Path
import asyncio

logger = logging.getLogger(__name__)

class TokenCounter:
    """Handles token counting operations."""
    
    def __init__(self, ai_client: AIClient):
        self.encoding = None
        try:
            if hasattr(ai_client, 'model'):
                self.encoding = tiktoken.encoding_for_model(ai_client.model)
        except Exception:
            logger.warning("Failed to initialize tiktoken encoding")
            
    def count_tokens(self, text: str) -> int:
        """Count tokens in text using tiktoken if available, otherwise estimate."""
        try:
            if self.encoding:
                return len(self.encoding.encode(text))
            return len(text.split()) * 1.3  # Rough estimation
        except Exception as e:
            logger.warning(f"Token counting failed: {str(e)}. Using rough estimation.")
            return len(text.split()) * 1.3
            
    def split_text(self, text: str, max_tokens: int = 8000) -> List[str]:
        """Split text into chunks that fit within token limit."""
        chunks = []
        current_chunk = []
        current_tokens = 0
        
        lines = text.split('\n')
        
        for line in lines:
            line_tokens = self.count_tokens(line)
            
            if line_tokens > max_tokens:
                if current_chunk:
                    chunks.append('\n'.join(current_chunk))
                    current_chunk = []
                    current_tokens = 0
                
                words = line.split()
                current_line = []
                current_line_tokens = 0
                
                for word in words:
                    word_tokens = self.count_tokens(word + ' ')
                    if current_line_tokens + word_tokens > max_tokens:
                        if current_line:
                            chunks.append(' '.join(current_line))
                        current_line = [word]
                        current_line_tokens = word_tokens
                    else:
                        current_line.append(word)
                        current_line_tokens += word_tokens
                
                if current_line:
                    chunks.append(' '.join(current_line))
                
            elif current_tokens + line_tokens > max_tokens:
                chunks.append('\n'.join(current_chunk))
                current_chunk = [line]
                current_tokens = line_tokens
            else:
                current_chunk.append(line)
                current_tokens += line_tokens
        
        if current_chunk:
            chunks.append('\n'.join(current_chunk))
        
        return chunks

class TranscriptLoader(PipelineStage):
    """Loads and validates transcript data."""
    
    def validate_dependencies(self, context: PipelineContext) -> bool:
        exists = context.transcript_path is not None and os.path.exists(context.transcript_path)
        logger.info(f"TranscriptLoader dependencies check - transcript_path: {context.transcript_path}, exists: {exists}")
        return exists
    
    def process(self, context: PipelineContext) -> PipelineContext:
        self.log_stage_start()
        try:
            logger.info(f"Loading transcript from {context.transcript_path}")
            with open(context.transcript_path, 'r') as f:
                context.transcript = f.read()
            
            if not context.transcript.strip():
                logger.error("Empty transcript file")
                raise ValueError("Empty transcript file")
                
            logger.info(f"Loaded transcript with {len(context.transcript)} characters")
            self.log_stage_complete()
            return context
            
        except Exception as e:
            logger.exception("Failed to load transcript")
            raise

class ChapterLoader(PipelineStage):
    """Loads and validates chapter data."""
    
    def validate_dependencies(self, context: PipelineContext) -> bool:
        return context.chapters_path is not None and os.path.exists(context.chapters_path)
    
    def process(self, context: PipelineContext) -> PipelineContext:
        self.log_stage_start()
        try:
            with open(context.chapters_path, 'r') as f:
                context.chapters = json.load(f)
            
            if not isinstance(context.chapters, list):
                raise ValueError("Invalid chapters format")
                
            logger.info(f"Loaded {len(context.chapters)} chapters from {context.chapters_path}")
            self.log_stage_complete()
            return context
            
        except Exception as e:
            logger.exception("Failed to load chapters")
            raise

class WebChapterDetector(PipelineStage):
    """Detects logical chapters in web content."""
    
    def __init__(self, ai_client: AIClient):
        self.ai_client = ai_client
        self.token_counter = TokenCounter(ai_client)
    
    def validate_dependencies(self, context: PipelineContext) -> bool:
        has_transcript = context.transcript is not None and len(context.transcript.strip()) > 0
        logger.info(f"WebChapterDetector dependencies check - has_transcript: {has_transcript}, transcript length: {len(context.transcript) if context.transcript else 0}")
        return has_transcript
    
    def process(self, context: PipelineContext) -> PipelineContext:
        self.log_stage_start()
        try:
            # Check if we already have chapters from WebExtractor
            if context.chapters and len(context.chapters) > 0:
                logger.info(f"Using {len(context.chapters)} existing chapters from WebExtractor")
                self.log_stage_complete()
                return context
                
            # Split transcript into chunks for processing, using smaller chunks like ChapterDetector
            chunks = self.token_counter.split_text(context.transcript, max_tokens=4000)
            all_chapters = []
            
            for i, chunk in enumerate(chunks):
                try:
                    prompt = f"""You are a precise and knowledgeable assistant specializing in detecting logical breaks and transitions in content.

Your task is to analyze this text segment and identify logical sections or chapters.
The text may contain markdown formatting which should be preserved.

Focus on detecting:
1. Major topic transitions and natural breaks
2. Section headings or topic changes
3. Distinct content areas
4. Natural thematic groupings
5. Hierarchical content structure

You MUST return a JSON object with a "chapters" key containing an array of chapter objects.
Each chapter object MUST have:
1. "title": clear, concise chapter title (max 50 chars)
2. "text": the full text content of the chapter
3. "summary": brief chapter summary (1-2 sentences)

Example format:
{{
    "chapters": [
        {{
            "title": "Introduction",
            "text": "The content of this section...",
            "summary": "Brief overview of the main concepts"
        }}
    ]
}}

Important:
- Preserve any markdown formatting in the text
- Each chapter should be a meaningful, self-contained segment
- Chapter titles should be descriptive but concise
- Look for clear topic transitions
- If unsure about a transition, don't create a chapter break

Here is the text to analyze{' (part ' + str(i+1) + '/' + str(len(chunks)) + ')' if len(chunks) > 1 else ''}:

{chunk}"""

                    response = self.ai_client.chat(
                        messages=[
                            {"role": "system", "content": "You are a precise and knowledgeable assistant specializing in detecting logical breaks and transitions in content. You MUST return ONLY valid JSON with NO additional text."},
                            {"role": "user", "content": prompt}
                        ],
                        temperature=0.3,
                        response_format={"type": "json_object"}
                    )
                    
                    if not response or "content" not in response:
                        continue
                        
                    # Parse the response
                    try:
                        chapters = json.loads(response["content"])
                        # Handle both array and object responses
                        if isinstance(chapters, dict):
                            if "chapters" in chapters:
                                chapters = chapters["chapters"]
                            elif "sections" in chapters:
                                chapters = chapters["sections"]
                            else:
                                # Try to find any array in the response
                                for key, value in chapters.items():
                                    if isinstance(value, list):
                                        chapters = value
                                        break
                        if not isinstance(chapters, list):
                            logger.warning(f"Expected list or dict with chapters but got {type(chapters)}")
                            continue
                    except json.JSONDecodeError:
                        logger.warning(f"Failed to parse AI response as JSON for chunk {i+1}")
                        continue
                    
                    # Validate chapters format
                    valid_chapters = []
                    for chapter in chapters:
                        if not isinstance(chapter, dict):
                            continue
                        if not all(key in chapter for key in ["title", "text", "summary"]):
                            logger.warning(f"Chapter missing required fields: {chapter}")
                            continue
                        valid_chapters.append(chapter)
                    
                    all_chapters.extend(valid_chapters)
                    logger.info(f"Detected {len(valid_chapters)} chapters in chunk {i+1}")
                    
                except Exception as e:
                    logger.warning(f"Failed to process chunk {i}: {str(e)}")
                    continue

            # Process all detected chapters
            if not all_chapters:
                logger.warning("No chapters were detected")
                return context

            # For web content, we assign sequential numbers as identifiers
            # and ensure chapters have consistent structure
            processed_chapters = []
            for i, chapter in enumerate(all_chapters):
                processed_chapter = {
                    "id": i + 1,
                    "title": chapter["title"],
                    "text": chapter["text"],
                    "summary": chapter["summary"]
                }
                processed_chapters.append(processed_chapter)
                
            context.chapters = processed_chapters
            logger.info(f"Processed {len(context.chapters)} chapters")
            
            # Save detected chapters
            if context.output_dir:
                chapters_path = os.path.join(context.output_dir, 'chapters.json')
                with open(chapters_path, 'w') as f:
                    json.dump(context.chapters, f, indent=2)
                logger.info(f"Saved detected chapters to {chapters_path}")
            
            self.log_stage_complete()
            return context
            
        except Exception as e:
            logger.exception("Chapter detection failed")
            raise

class ChapterDetector(PipelineStage):
    """Detects logical chapter breaks in transcript."""
    
    def __init__(self, ai_client: AIClient):
        self.ai_client = ai_client
    
    def validate_dependencies(self, context: PipelineContext) -> bool:
        return context.transcript is not None
        
    def process(self, context: PipelineContext) -> PipelineContext:
        self.log_stage_start()
        try:
            # Initialize token counter for chunking - use smaller chunks for better detection
            token_counter = TokenCounter(self.ai_client)
            chunks = token_counter.split_text(context.transcript, max_tokens=4000)

            # Process each chunk and identify potential chapter breaks
            all_chapters = []
            for i, chunk in enumerate(chunks):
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

Here is the text to analyze:

{chunk}"""

                response = self.ai_client.chat(
                    messages=[
                        {"role": "system", "content": "You are a precise and knowledgeable assistant specializing in detecting logical breaks and transitions in content. You MUST return ONLY valid JSON with NO additional text."},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.3,
                    response_format={"type": "json_object"}
                )

                if not response or "content" not in response:
                    logger.warning("Invalid response from AI client")
                    continue

                try:
                    # Try to parse the response content as JSON
                    detected_chapters = json.loads(response["content"])
                    
                    # Handle both list and dictionary responses
                    if isinstance(detected_chapters, dict) and "chapters" in detected_chapters:
                        detected_chapters = detected_chapters["chapters"]
                    elif not isinstance(detected_chapters, list):
                        logger.warning(f"Expected list or dict with 'chapters' key but got {type(detected_chapters)}")
                        continue
                    
                    # Filter out any chapters without valid timestamps
                    valid_chapters = []
                    for chapter in detected_chapters:
                        if not chapter.get("start") or not chapter.get("title"):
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
                    
                    all_chapters.extend(valid_chapters)
                    logger.info(f"Detected {len(valid_chapters)} chapters in chunk {i+1}")
                    
                except json.JSONDecodeError as e:
                    logger.warning(f"Failed to parse AI response as JSON: {str(e)}")
                    continue

            # Process all detected chapters
            if not all_chapters:
                logger.warning("No chapters were detected")
                return context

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
            for i, chapter in enumerate(merged_chapters):
                # Convert start time to decimal before storing
                start_time = self._parse_timestamp(chapter["start"])
                chapter["start"] = start_time  # Store as decimal instead of string
                
                # Calculate and store end time as decimal
                if i < len(merged_chapters) - 1:
                    end_time = self._parse_timestamp(merged_chapters[i + 1]["start"])
                    chapter["end"] = end_time  # Store as decimal instead of string
                else:
                    end_time = float('inf')
                
                chapter_text = []
                for line in context.transcript.split('\n'):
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

                chapter["text"] = '\n'.join(filter(None, chapter_text))
                
                # Add end timestamp
                if i < len(merged_chapters) - 1:
                    chapter["end"] = self._parse_timestamp(merged_chapters[i + 1]["start"])

            context.chapters = merged_chapters
                
            logger.info(f"Detected {len(context.chapters)} chapters")
            
            # Save detected chapters
            if context.output_dir:
                chapters_path = os.path.join(context.output_dir, 'chapters.json')
                with open(chapters_path, 'w') as f:
                    json.dump(context.chapters, f, indent=2)
                logger.info(f"Saved detected chapters to {chapters_path}")
            
            self.log_stage_complete()
            return context
            
        except Exception as e:
            logger.exception("Chapter detection failed")
            raise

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
        except Exception as e:
            logger.warning(f"Failed to parse timestamp {timestamp}: {str(e)}")
            return 0.0

class ChunkedProcessor(PipelineStage):
    """Base class for pipeline stages that need to process content in chunks."""
    
    def __init__(self, ai_client: AIClient, max_tokens: int = 12000):
        self.ai_client = ai_client
        self.max_tokens = max_tokens
        self.token_counter = TokenCounter(ai_client)
    
    def process_chunks(self, text: str, system_prompt: str, user_prompt_template: str) -> List[Any]:
        """Process text in chunks with given prompts."""
        chunks = self.token_counter.split_text(text, self.max_tokens)
        results = []
        
        for i, chunk in enumerate(chunks):
            try:
                # Format user prompt with chunk-specific info
                user_prompt = user_prompt_template.format(
                    chunk_info=f"part {i+1}/{len(chunks)}" if len(chunks) > 1 else "",
                    content=chunk
                )
                
                response = self.ai_client.chat(
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt}
                    ],
                    temperature=0.3
                )
                
                if response and "content" in response:
                    results.append(response["content"])
                    
            except Exception as e:
                logger.warning(f"Failed to process chunk {i}: {str(e)}")
                
        return results
    
    def combine_results(self, results: List[str], system_prompt: str, user_prompt: str) -> str:
        """Combine multiple chunk results into one."""
        if not results:
            return ""
        if len(results) == 1:
            return results[0]
            
        try:
            response = self.ai_client.chat(
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"{user_prompt}\n\n{' '.join(results)}"}
                ],
                temperature=0.3
            )
            
            return response["content"] if response and "content" in response else " ".join(results)
            
        except Exception as e:
            logger.warning(f"Failed to combine results: {str(e)}")
            return " ".join(results)
    
    def validate_dependencies(self, context: PipelineContext) -> bool:
        return context.chapters_path is not None and os.path.exists(context.chapters_path)
    
    def process(self, context: PipelineContext) -> PipelineContext:
        self.log_stage_start()
        try:
            with open(context.chapters_path, 'r') as f:
                context.chapters = json.load(f)
            
            if not isinstance(context.chapters, list):
                raise ValueError("Invalid chapters format")
                
            logger.info(f"Loaded {len(context.chapters)} chapters from {context.chapters_path}")
            self.log_stage_complete()
            return context
            
        except Exception as e:
            logger.exception("Failed to load chapters")
            raise

class TranscriptSummarizer(PipelineStage):
    """Generates summary for complete transcript."""
    
    def __init__(self, ai_client: AIClient):
        self.ai_client = ai_client
        self.token_counter = TokenCounter(ai_client)
    
    def validate_dependencies(self, context: PipelineContext) -> bool:
        has_transcript = context.transcript is not None and len(context.transcript.strip()) > 0
        logger.info(f"TranscriptSummarizer dependencies check - has_transcript: {has_transcript}, transcript length: {len(context.transcript) if context.transcript else 0}")
        return has_transcript
    
    def process(self, context: PipelineContext) -> PipelineContext:
        self.log_stage_start()
        try:
            logger.info("Splitting transcript into chunks...")
            chunks = self.token_counter.split_text(context.transcript)
            logger.info(f"Split transcript into {len(chunks)} chunks")
            summaries = []
            
            for i, chunk in enumerate(chunks):
                logger.info(f"Processing chunk {i+1}/{len(chunks)} with length {len(chunk)}")
                response = self.ai_client.chat(
                    messages=[
                        {"role": "system", "content": "You are a precise and knowledgeable assistant specializing in technical content summarization."},
                        {"role": "user", "content": f"Summarize this video segment (part {i+1}/{len(chunks)}). Focus on main points, technical details, and practical applications. Be clear and concise.\n\n{chunk}"}
                    ],
                    temperature=0.3
                )
                
                if response and "content" in response:
                    logger.info(f"Got summary for chunk {i+1} with length {len(response['content'])}")
                    summaries.append(response["content"])
                else:
                    logger.warning(f"Failed to get summary for chunk {i+1}")
            
            if summaries:
                if len(summaries) == 1:
                    logger.info("Using single chunk summary")
                    context.summary = summaries[0]
                else:
                    logger.info(f"Combining {len(summaries)} chunk summaries")
                    combined = self._combine_summaries(summaries)
                    context.summary = combined
                logger.info(f"Final summary length: {len(context.summary)}")
            else:
                logger.warning("No summaries were generated")
            
            logger.info("Generated transcript summary")
            self.log_stage_complete()
            return context
            
        except Exception as e:
            logger.exception("Failed to summarize transcript")
            raise
    
    def _combine_summaries(self, summaries: List[str]) -> str:
        """Combine multiple summaries into one coherent summary."""
        try:
            logger.info("Attempting to combine summaries")
            response = self.ai_client.chat(
                messages=[
                    {"role": "system", "content": "You are a precise and knowledgeable assistant specializing in technical content summarization."},
                    {"role": "user", "content": f"Combine these summaries into a single coherent summary:\n\n{' '.join(summaries)}\n\nCreate a clear, focused summary that maintains key points."}
                ],
                temperature=0.3
            )
            
            if response and "content" in response:
                logger.info("Successfully combined summaries")
                return response["content"]
            else:
                logger.warning("Failed to get combined summary response, falling back to concatenation")
                return " ".join(summaries)
            
        except Exception as e:
            logger.warning(f"Failed to combine summaries: {str(e)}")
            return " ".join(summaries)

class ChapterSummarizer(PipelineStage):
    """Generates summaries for individual chapters."""
    
    def __init__(self, ai_client: AIClient):
        self.ai_client = ai_client
        self.token_counter = TokenCounter(ai_client)
    
    def validate_dependencies(self, context: PipelineContext) -> bool:
        return context.chapters is not None and len(context.chapters) > 0

    async def _generate_chapter_summary(self, chapter: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Generate summary for a single chapter asynchronously."""
        text = chapter.get('text', '')
        if not text.strip():
            return None
        
        chunks = self.token_counter.split_text(text)
        chapter_summaries = []
        
        for chunk in chunks:
            response = await self.ai_client.achat(
                messages=[
                    {"role": "system", "content": "You are a precise and knowledgeable assistant specializing in technical content summarization. For each point in your summary, you MUST include the exact timestamp from the source text where that point is discussed."},
                    {"role": "user", "content": f"""Provide a clear, direct summary of the key points in this content. Each point MUST include the exact timestamp from the source text where it appears.

The text contains timestamps in the format [HH:MM:SS.NNNNNN]. Extract these timestamps and include them with each point.

Example format:
- At [00:01:23] the speaker discusses the first key point about X
- The second major point about Y is explained [00:02:45]
- A critical insight about Z is shared [00:03:15]

Content to summarize:

{chunk}"""}
                ],
                temperature=0.3
            )
            
            if response and "content" in response:
                chapter_summaries.append(response["content"])
        
        if chapter_summaries:
            summary = chapter_summaries[0] if len(chapter_summaries) == 1 else self._combine_summaries(chapter_summaries)
            # Get end timestamp, if not present for last chapter use empty string
            end_time = chapter.get('end', '')
            
            return {
                'start': chapter.get('start', ''),
                'end': end_time,
                'summary': summary
            }
        return None

    async def _process_chapters_parallel(self, context: PipelineContext) -> List[Dict[str, Any]]:
        """Process all chapters in parallel."""
        tasks = []
        for chapter in context.chapters:
            # Skip if we already have a summary for this chapter
            start_time = chapter.get('start', '')
            if any(cs['start'] == start_time for cs in context.chapter_summaries):
                logger.info(f"Skipping chapter starting at {start_time} - summary already exists")
                continue
            
            tasks.append(self._generate_chapter_summary(chapter))
        
        if not tasks:
            return []
            
        # Run all tasks concurrently
        results = await asyncio.gather(*tasks)
        # Filter out None results
        return [summary for summary in results if summary]

    async def _process_summaries(self, context: PipelineContext) -> List[Dict[str, Any]]:
        """Process chapter summaries asynchronously."""
        return await self._process_chapters_parallel(context)

    def process(self, context: PipelineContext) -> PipelineContext:
        self.log_stage_start()
        try:
            # Load existing summaries if they exist
            summaries_path = os.path.join(context.output_dir, 'chapter_summaries.json')
            if os.path.exists(summaries_path):
                try:
                    with open(summaries_path, 'r') as f:
                        context.chapter_summaries = json.load(f)
                except json.JSONDecodeError:
                    logger.warning("Failed to load existing chapter summaries, starting fresh")
                    context.chapter_summaries = []
            
            # Process chapters asynchronously
            try:
                new_summaries = asyncio.run(self._process_summaries(context))
            except RuntimeError as e:
                if "Event loop is closed" in str(e):
                    # If event loop is closed, we're likely in an existing event loop
                    # Get the current event loop and use it
                    loop = asyncio.get_event_loop()
                    new_summaries = loop.run_until_complete(self._process_summaries(context))
            
            if new_summaries:
                # Append new summaries and save
                context.chapter_summaries.extend(new_summaries)
                # Sort summaries by start time
                context.chapter_summaries.sort(key=lambda x: float(x['start']) if isinstance(x['start'], (int, float, str)) else 0)
                
                with open(summaries_path, 'w') as f:
                    json.dump(context.chapter_summaries, f, indent=2)
                logger.info(f"Successfully saved {len(new_summaries)} new chapter summaries")
            
            self.log_stage_complete()
            return context
            
        except Exception as e:
            logger.exception("Failed to summarize chapters")
            raise

    def _combine_summaries(self, summaries: List[str]) -> str:
        """Combine multiple chapter summaries into one."""
        try:
            response = self.ai_client.chat(
                messages=[
                    {"role": "system", "content": "You are a precise and knowledgeable assistant specializing in technical content summarization. Maintain all timestamps when combining summaries."},
                    {"role": "user", "content": f"Combine these chapter segment summaries into a single coherent summary, preserving all timestamps:\n\n{' '.join(summaries)}\n\nMaintain all timestamps and ensure they appear in chronological order."}
                ],
                temperature=0.3
            )
            
            return response["content"] if response and "content" in response else " ".join(summaries)
            
        except Exception as e:
            logger.warning(f"Failed to combine chapter summaries: {str(e)}")
            return " ".join(summaries)

class TranscriptFixer(PipelineStage):
    """Fixes transcription errors in the transcript."""
    
    def __init__(self, ai_client: AIClient):
        self.ai_client = ai_client
        self.token_counter = TokenCounter(ai_client)
        self.corrections = []
    
    def validate_dependencies(self, context: PipelineContext) -> bool:
        return context.transcript is not None
    
    def process(self, context: PipelineContext) -> PipelineContext:
        self.log_stage_start()
        try:
            # Save original transcript
            if context.output_dir:
                old_path = os.path.join(context.output_dir, 'transcript.old')
                with open(old_path, 'w') as f:
                    f.write(context.transcript)
                logger.info(f"Saved original transcript to {old_path}")
                
                # Check for video metadata
                metadata_path = os.path.join(context.output_dir, 'video_metadata.json')
                title = None
                description = None
                keywords = None
                if os.path.exists(metadata_path):
                    try:
                        with open(metadata_path, 'r') as f:
                            metadata = json.load(f)
                            title = metadata.get('title')
                            description = metadata.get('description')
                            keywords = metadata.get('keywords')
                    except Exception as e:
                        logger.warning(f"Failed to read video metadata: {str(e)}")
            
            # Split transcript into chunks
            chunks = self.token_counter.split_text(context.transcript)
            corrected_chunks = []
            
            # Process each chunk
            for chunk in chunks:
                # Build system prompt with title if available
                system_prompt = "You are a precise assistant that identifies and fixes transcription errors. Use context to correct any misheard words or phrases."
                if title:
                    system_prompt += f" <<Title>>: {title}"
                if description:
                    system_prompt += f" <<Description>>: {description}"
                if keywords:
                    system_prompt += f" <<Keywords>>: {keywords}"
                
                # Analyze chunk for transcription errors
                response = self.ai_client.chat(
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": f"Analyze this transcript chunk for errors and provide a corrected version. Leave timestamps untouched. \n\n{chunk}"}
                    ],
                    temperature=0.1
                )
                
                if response and "content" in response:
                    corrected_chunk = response["content"]
                    corrected_chunks.append(corrected_chunk)
            
            # Combine corrected chunks
            if corrected_chunks:
                new_transcript = '\n'.join(corrected_chunks)
                context.transcript = new_transcript
                
                # Save corrected transcript
                if context.output_dir:
                    new_path = os.path.join(context.output_dir, 'transcript.txt')
                    with open(new_path, 'w') as f:
                        f.write(new_transcript)
                    logger.info(f"Saved corrected transcript to {new_path}")
            
            self.log_stage_complete()
            return context
            
        except Exception as e:
            logger.exception("Failed to fix transcript")
            raise

class ResultWriter(PipelineStage):
    """Writes results to files."""
    
    def validate_dependencies(self, context: PipelineContext) -> bool:
        return True
    
    def process(self, context: PipelineContext) -> PipelineContext:
        self.log_stage_start()
        try:
            # Save transcript summary
            if context.summary:
                summary_path = os.path.join(context.output_dir, 'summary.txt')
                with open(summary_path, 'w') as f:
                    f.write(context.summary)
                logger.info(f"Saved transcript summary to {summary_path}")
            
            # Save chapter summaries
            if context.chapter_summaries:
                chapter_summaries_path = os.path.join(context.output_dir, 'chapter_summaries.json')
                with open(chapter_summaries_path, 'w') as f:
                    json.dump(context.chapter_summaries, f, indent=2)
                logger.info(f"Saved chapter summaries to {chapter_summaries_path}")
            
            self.log_stage_complete()
            return context
            
        except Exception as e:
            logger.exception("Failed to write results")
            raise

class OverviewGenerator(PipelineStage):
    """Generates structured overview with summary, key points, and key questions."""
    
    def __init__(self, ai_client: AIClient):
        self.ai_client = ai_client
        self.token_counter = TokenCounter(ai_client)
    
    def validate_dependencies(self, context: PipelineContext) -> bool:
        has_transcript = context.transcript is not None and len(context.transcript.strip()) > 0
        logger.info(f"OverviewGenerator dependencies check - has_transcript: {has_transcript}")
        return has_transcript

    async def _generate_overview_summary(self, text: str) -> str:
        """Generate a concise one-paragraph overview of the content."""
        response = await self.ai_client.achat(
            messages=[
                {"role": "system", "content": "You are a precise assistant that creates concise, informative overviews. Focus on the main theme and key takeaways."},
                {"role": "user", "content": f"""Write a single paragraph that provides a clear, concise overview of this content. 
                Focus on the main purpose, key themes, and most important takeaways.
                Keep it under 100 words and make every word count.

                Return response as a JSON object with a single 'summary' field containing the overview text.

                Content to summarize:
                {text}"""}
            ],
            temperature=0.3,
            response_format={"type": "json_object"}
        )
        if response and "content" in response:
            try:
                return json.loads(response["content"])["summary"]
            except (json.JSONDecodeError, KeyError):
                return ""
        return ""

    async def _generate_key_points(self, text: str) -> List[str]:
        """Generate a list of key points from the content."""
        response = await self.ai_client.achat(
            messages=[
                {"role": "system", "content": "You are a precise assistant that identifies and articulates key points from content."},
                {"role": "user", "content": f"""Extract 3 key points from this content.
                Each point should be:
                - Clear and specific
                - Self-contained and meaningful
                - Focused on important concepts, insights, or findings
                - Written in a concise, actionable way

                Return response as a JSON object with a 'points' array containing each point as a plain string.
                Do not include numbers or bullet points.

                Content to analyze:
                {text}"""}
            ],
            temperature=0.3,
            response_format={"type": "json_object"}
        )
        
        if response and "content" in response:
            try:
                return json.loads(response["content"])["points"]
            except (json.JSONDecodeError, KeyError):
                return []
        return []

    async def _generate_key_questions(self, text: str) -> List[str]:
        """Generate a list of key questions raised by the content."""
        response = await self.ai_client.achat(
            messages=[
                {"role": "system", "content": "You are a precise assistant that identifies important questions raised by content."},
                {"role": "user", "content": f"""Identify 2 key questions that this content raises or addresses.
                Focus on questions that:
                - Challenge understanding
                - Promote critical thinking
                - Address core concepts
                - Highlight important implications

                Return response as a JSON object with a 'questions' array containing each question as a plain string.
                Do not include numbers, bullet points, or explanations.

                Content to analyze:
                {text}"""}
            ],
            temperature=0.3,
            response_format={"type": "json_object"}
        )
        
        if response and "content" in response:
            try:
                return json.loads(response["content"])["questions"]
            except (json.JSONDecodeError, KeyError):
                return []
        return []

    async def _process_chunk_parallel(self, chunk: str) -> Dict[str, Any]:
        """Process a single chunk of text for all overview components in parallel."""
        tasks = [
            self._generate_overview_summary(chunk),
            self._generate_key_points(chunk),
            self._generate_key_questions(chunk)
        ]
        overview, points, questions = await asyncio.gather(*tasks)
        
        return {
            "overview": overview,
            "key_points": points,
            "key_questions": questions
        }

    async def _curate_key_points(self, points: List[str]) -> List[str]:
        """Use LLM to curate and deduplicate key points."""
        if not points:
            return []
            
        response = await self.ai_client.achat(
            messages=[
                {"role": "system", "content": "You are a precise assistant that curates and refines key points, removing duplicates and selecting the most important ones."},
                {"role": "user", "content": f"""Review these key points and create a curated list of 5-7 most important, non-redundant points.
                Combine similar points and prioritize the most significant insights.
                Return as a JSON object with a 'points' array containing each point as a plain string.
                
                Key points to curate:
                {json.dumps(points, indent=2)}"""}
            ],
            temperature=0.3,
            response_format={"type": "json_object"}
        )
        
        if response and "content" in response:
            try:
                return json.loads(response["content"])["points"]
            except (json.JSONDecodeError, KeyError):
                return []
        return []

    async def _curate_key_questions(self, questions: List[str]) -> List[str]:
        """Use LLM to curate and deduplicate key questions."""
        if not questions:
            return []
            
        response = await self.ai_client.achat(
            messages=[
                {"role": "system", "content": "You are a precise assistant that curates and refines key questions, removing duplicates and selecting the most important ones."},
                {"role": "user", "content": f"""Review these questions and create a curated list of 5-7 most important, non-redundant questions.
                Combine similar questions and prioritize those that:
                - Challenge understanding
                - Address core concepts
                - Promote critical thinking
                
                Return as a JSON object with a 'questions' array containing each question as a plain string.
                
                Questions to curate:
                {json.dumps(questions, indent=2)}"""}
            ],
            temperature=0.3,
            response_format={"type": "json_object"}
        )
        
        if response and "content" in response:
            try:
                return json.loads(response["content"])["questions"]
            except (json.JSONDecodeError, KeyError):
                return []
        return []

    async def _process_overview(self, context: PipelineContext) -> Dict[str, Any]:
        """Process overview generation asynchronously."""
        # Split transcript into chunks for processing
        chunks = self.token_counter.split_text(context.transcript)
        logger.info(f"Split transcript into {len(chunks)} chunks for overview generation")

        # Process chunks in parallel
        tasks = [self._process_chunk_parallel(chunk) for chunk in chunks]
        chunk_results = await asyncio.gather(*tasks)
        
        # Combine results
        overview = await self._combine_overviews(chunk_results)
        return overview

    def process(self, context: PipelineContext) -> PipelineContext:
        self.log_stage_start()
        try:
            # Check for existing overview
            overview_path = os.path.join(context.output_dir, 'overview.json')
            if os.path.exists(overview_path) and not context.overview:
                try:
                    with open(overview_path, 'r') as f:
                        context.overview = json.load(f)
                    logger.info("Loaded existing overview")
                    return context
                except json.JSONDecodeError:
                    logger.warning("Failed to load existing overview, generating new one")

            # Use asyncio.run to handle the async processing
            try:
                context.overview = asyncio.run(self._process_overview(context))
            except RuntimeError as e:
                if "Event loop is closed" in str(e):
                    # If event loop is closed, we're likely in an existing event loop
                    # Get the current event loop and use it
                    loop = asyncio.get_event_loop()
                    context.overview = loop.run_until_complete(self._process_overview(context))

            # Save overview to file
            if context.overview:
                with open(overview_path, 'w') as f:
                    json.dump(context.overview, f, indent=2)
                logger.info(f"Saved overview to {overview_path}")

            self.log_stage_complete()
            return context

        except Exception as e:
            logger.exception("Failed to generate overview")
            raise
    
    async def _combine_overviews(self, overviews: List[Dict]) -> Dict:
        """Combine multiple overviews into one coherent overview."""
        combined = {
            "overview": "",
            "key_points": [],
            "key_questions": []
        }
        
        # First combine all overviews
        for overview in overviews:
            if "overview" in overview:
                combined["overview"] += " " + overview["overview"]
            
            if "key_points" in overview:
                combined["key_points"].extend(overview["key_points"])
            
            if "key_questions" in overview:
                combined["key_questions"].extend(overview["key_questions"])
        
        # Clean up summary by removing extra spaces
        combined["overview"] = " ".join(combined["overview"].split())
        
        # Use existing event loop for curation
        curated_points, curated_questions = await asyncio.gather(
            self._curate_key_points(combined["key_points"]),
            self._curate_key_questions(combined["key_questions"])
        )
        
        combined["key_points"] = curated_points
        combined["key_questions"] = curated_questions
        
        return combined

class QAGenerator(PipelineStage):
    """Generates Q&A pairs for each chapter based on its content."""
    
    def __init__(self, ai_client: AIClient):
        self.ai_client = ai_client
        self.token_counter = TokenCounter(ai_client)

    def validate_dependencies(self, context: PipelineContext) -> bool:
        """Validate that required dependencies are present in context."""
        if not context.chapters:
            logger.error("No chapters available in context")
            return False
        return True

    async def _generate_qa_for_chapter(self, chapter: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Generate Q&A pairs for a single chapter asynchronously."""
        chapter_title = chapter.get('title', '')
        chapter_text = chapter.get('text', '')
        
        if not chapter_text:
            logger.warning(f"No text found for chapter '{chapter_title}', skipping")
            return []

        logger.info(f"Processing chapter '{chapter_title}' with {len(chapter_text)} characters of text")

        prompt = f"""
You are an expert question generator designed to help learners recall and apply concepts.
Your goal is to produce quiz questions that cover a variety of learning objectives:
- Basic recall
- Conceptual understanding
- Application/scenario-based
- Reflection prompts (open-ended)

For the following chapter content, generate 4 questions:
- 3 multiple-choice questions with 4 options each
- 1 free-response question

Chapter Title: {chapter_title}
Chapter Content: {chapter_text}

Follow these rules:
1. Each question should be short and clear
2. For multiple-choice questions:
   - Provide 4 options
   - Exactly one correct answer
   - Short explanations for all options
3. For open-ended questions:
   - Provide expected answer or key points
4. Output must be valid JSON

Output format:
[
  {{
    "type": "MULTIPLE_CHOICE",
    "question": "string",
    "chapter_title": "string",
    "options": [
      {{
        "answer": "string",
        "isCorrect": boolean,
        "explanation": "string"
      }}
    ]
  }},
  {{
    "type": "FREE_RESPONSE",
    "question": "string",
    "chapter_title": "string",
    "expectedAnswer": "string"
  }}
]
"""
        try:
            logger.info(f"Generating Q&A pairs for chapter: {chapter_title}")
            response = await self.ai_client.achat(
                messages=[{"role": "user", "content": prompt}],
                response_format={"type": "json_object"}
            )
            
            # Parse response content
            response_content = response.get("content", "{}")
            logger.debug(f"Response content: {response_content}")
            
            try:
                parsed_response = json.loads(response_content)
                # Handle both array and object responses
                chapter_qa = parsed_response if isinstance(parsed_response, list) else parsed_response.get("questions", [])
                
                if not chapter_qa:
                    logger.warning(f"No Q&A pairs generated for chapter '{chapter_title}'")
                    return []
                    
                logger.info(f"Successfully parsed {len(chapter_qa)} Q&A pairs")
                
                # Add chapter metadata
                for qa in chapter_qa:
                    qa['chapter_title'] = chapter_title
                    qa['chapter_start'] = chapter.get('start', 0)
                
                return chapter_qa
                
            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse Q&A response for chapter '{chapter_title}': {str(e)}")
                logger.error(f"Invalid JSON response: {response_content}")
                return []
            except Exception as e:
                logger.error(f"Failed to process Q&A for chapter '{chapter_title}': {str(e)}")
                return []
                
        except Exception as e:
            logger.error(f"Failed to generate Q&A for chapter '{chapter_title}': {str(e)}")
            return []

    async def _process_chapters_parallel(self, context: PipelineContext) -> List[Dict[str, Any]]:
        """Process all chapters in parallel."""
        tasks = []
        for chapter in context.chapters:
            # Skip if we already have Q&A pairs for this chapter
            chapter_title = chapter.get('title', '')
            if any(qa['chapter_title'] == chapter_title for qa in context.qa_pairs):
                logger.info(f"Skipping chapter '{chapter_title}' - Q&A pairs already exist")
                continue
            
            tasks.append(self._generate_qa_for_chapter(chapter))
        
        if not tasks:
            return []
            
        # Run all tasks concurrently
        results = await asyncio.gather(*tasks)
        # Flatten results list and filter out empty results
        return [qa for chapter_qas in results for qa in chapter_qas if qa]

    async def _process_qa(self, context: PipelineContext) -> List[Dict[str, Any]]:
        """Process Q&A generation asynchronously."""
        return await self._process_chapters_parallel(context)

    def process(self, context: PipelineContext) -> PipelineContext:
        self.log_stage_start()
        try:
            # Check for existing QA pairs
            qa_path = os.path.join(context.output_dir, 'qa_pairs.json')
            if os.path.exists(qa_path) and not context.qa_pairs:
                try:
                    with open(qa_path, 'r') as f:
                        context.qa_pairs = json.load(f)
                    logger.info("Loaded existing QA pairs")
                    return context
                except json.JSONDecodeError:
                    logger.warning("Failed to load existing QA pairs, generating new ones")

            # Process Q&A generation asynchronously
            try:
                qa_pairs = asyncio.run(self._process_qa(context))
            except RuntimeError as e:
                if "Event loop is closed" in str(e):
                    # If event loop is closed, we're likely in an existing event loop
                    # Get the current event loop and use it
                    loop = asyncio.get_event_loop()
                    qa_pairs = loop.run_until_complete(self._process_qa(context))

            if qa_pairs:
                context.qa_pairs = qa_pairs
                # Save QA pairs to file
                with open(qa_path, 'w') as f:
                    json.dump(qa_pairs, f, indent=2)
                logger.info(f"Saved {len(qa_pairs)} QA pairs to {qa_path}")

            self.log_stage_complete()
            return context

        except Exception as e:
            logger.exception("Failed to generate QA pairs")
            raise

class WebChapterSummarizer(PipelineStage):
    """Generates summaries for web content chapters."""
    
    def __init__(self, ai_client: AIClient):
        self.ai_client = ai_client
        self.token_counter = TokenCounter(ai_client)
    
    def validate_dependencies(self, context: PipelineContext) -> bool:
        return context.chapters is not None and len(context.chapters) > 0

    def process(self, context: PipelineContext) -> PipelineContext:
        self.log_stage_start()
        try:
            summaries = []
            for chapter in context.chapters:
                text = chapter.get('text', '')
                if not text.strip():
                    continue
                    
                response = self.ai_client.chat(
                    messages=[
                        {"role": "system", "content": "You are a precise assistant that creates concise summaries."},
                        {"role": "user", "content": f"Summarize this section:\n\n{text}"}
                    ],
                    temperature=0.3
                )
                
                if response and "content" in response:
                    summaries.append({
                        'id': chapter.get('id', ''),
                        'title': chapter.get('title', ''),
                        'summary': response["content"]
                    })
            
            context.chapter_summaries = summaries
            
            # Save chapter summaries
            if context.output_dir:
                summaries_path = os.path.join(context.output_dir, 'chapter_summaries.json')
                with open(summaries_path, 'w') as f:
                    json.dump(summaries, f, indent=2)
                logger.info(f"Saved chapter summaries to {summaries_path}")
            
            self.log_stage_complete()
            return context
            
        except Exception as e:
            logger.exception("Failed to summarize web chapters")
            raise

class ContentSummarizer:
    """Processes content through various stages to generate summaries and analysis."""
    
    def __init__(self, ai_client: AIClient, context_type: str = 'video', chapter_ai_client: Optional[AIClient] = None):
        """Initialize with appropriate pipeline stages based on context type."""
        self.context_type = context_type
        self.ai_client = ai_client
        self.chapter_ai_client = chapter_ai_client or ai_client
        
        # Common stages
        self.transcript_loader = TranscriptLoader()
        self.transcript_summarizer = TranscriptSummarizer(ai_client)
        self.overview_generator = OverviewGenerator(ai_client)
        self.qa_generator = QAGenerator(ai_client)
        
        # Context-specific stages
        if context_type == 'web':
            self.chapter_detector = WebChapterDetector(self.chapter_ai_client)
            self.chapter_summarizer = WebChapterSummarizer(ai_client)
        else:
            self.chapter_detector = ChapterDetector(self.chapter_ai_client)
            self.chapter_summarizer = ChapterSummarizer(ai_client)

        self.result_writer = ResultWriter()
        
        # Define pipeline stages
        self.stages = {
            'transcript': [self.transcript_loader, self.transcript_summarizer],
            'chapter_detection': [self.chapter_detector],
            'chapters': [self.chapter_summarizer],
            'qa': [self.qa_generator],
            'overview': [self.overview_generator],
            'results': [self.result_writer]
        }
        
        logger.info(f"ContentSummarizer initialized with {context_type} pipeline stages")

    def process_with_options(self, 
                           transcript_path: Optional[str],
                           chapters_path: Optional[str],
                           output_dir: str,
                           options: ProcessingOptions,
                           learning_style: Optional[Any] = None) -> Dict[str, str]:
        """Process content with given options."""
        results = {}
        qa_pairs_path = Path(output_dir) / 'qa_pairs.json'
        summary_path = Path(output_dir) / 'summary.txt'
        chapters_json_path = Path(output_dir) / 'chapters.json'
        chapter_summaries_path = Path(output_dir) / 'chapter_summaries.json'
        overview_path = Path(output_dir) / 'overview.json'

        # Initialize context
        context = PipelineContext(output_dir=output_dir, transcript_path=transcript_path, chapters_path=chapters_path)

        try:
            # Load transcript first if needed for any operation
            if transcript_path:
                logger.info("Loading transcript...")
                transcript_loader = TranscriptLoader()
                if transcript_loader.validate_dependencies(context):
                    context = transcript_loader.process(context)
                    logger.info(f"Transcript loaded successfully with {len(context.transcript)} characters")
                else:
                    logger.error("Failed to load transcript")
                    return results

            # Process transcript summary if requested
            if options.transcript_summary and transcript_path:
                if not summary_path.exists() or options.overwrite:
                    logger.info("=== Processing Transcript Summary ===")
                    logger.info("Starting transcript summarization...")
                    for stage in self.stages['transcript']:
                        if isinstance(stage, TranscriptSummarizer):
                            if stage.validate_dependencies(context):
                                context = stage.process(context)
                                logger.info("Transcript summary completed")
                                # Save summary
                                with open(summary_path, 'w') as f:
                                    f.write(context.summary)
                                results['summary_path'] = str(summary_path)
                else:
                    logger.info("SKIPPING: Transcript summary already exists and overwrite is disabled")
                    results['summary_path'] = str(summary_path)
            
            # Process chapter detection if requested or needed for Q&A generation
            if (options.chapters or options.qa_generation) and transcript_path:
                if not chapters_json_path.exists() or options.overwrite:
                    logger.info("=== Processing Chapter Detection ===")
                    logger.info("Starting chapter detection...")
                    
                    # Run chapter detection
                    for stage in self.stages['chapter_detection']:
                        if isinstance(stage, WebChapterDetector):
                            if stage.validate_dependencies(context):
                                context = stage.process(context)
                                logger.info("Chapter detection completed")
                                if context.chapters:
                                    # Save chapters
                                    with open(chapters_json_path, 'w') as f:
                                        json.dump(context.chapters, f, indent=2)
                                    results['chapters_path'] = str(chapters_json_path)
                                    logger.info(f"Saved {len(context.chapters)} chapters to {chapters_json_path}")
                                else:
                                    logger.warning("No chapters were detected")
                                    if options.qa_generation:
                                        logger.error("Cannot generate Q&A pairs without chapters")
                                        return results
                else:
                    logger.info("SKIPPING: Chapters already exist and overwrite is disabled")
                    results['chapters_path'] = str(chapters_json_path)

            # Process chapter summaries and Q&A if requested and we have chapters
            if options.chapter_summary or options.qa_generation:
                # First ensure we have chapters loaded
                if not context.chapters:
                    if chapters_json_path.exists():
                        try:
                            with open(chapters_json_path, 'r') as f:
                                context.chapters = json.load(f)
                            logger.info(f"Loaded {len(context.chapters)} existing chapters")
                        except Exception as e:
                            logger.error(f"Failed to load chapters: {str(e)}")
                            return results
                    else:
                        logger.error("No chapters available for processing - chapters must be generated first")
                        return results

                # Process chapter summaries if requested
                if options.chapter_summary:
                    if not chapter_summaries_path.exists() or options.overwrite:
                        logger.info("=== Processing Chapter Summaries ===")
                        logger.info("Starting chapter processing...")
                        
                        # Initialize chapter_summaries list if not present
                        if not context.chapter_summaries:
                            context.chapter_summaries = []
                            
                        # Process chapter summaries
                        for stage in self.stages['chapters']:
                            if isinstance(stage, ChapterSummarizer):
                                if stage.validate_dependencies(context):
                                    context = stage.process(context)
                                    logger.info("Chapter summaries completed")
                                    # Save chapter summaries
                                    with open(chapter_summaries_path, 'w') as f:
                                        json.dump(context.chapter_summaries, f, indent=2)
                                    results['chapter_summaries_path'] = str(chapter_summaries_path)
                    else:
                        logger.info("SKIPPING: Chapter summaries already exist and overwrite is disabled")
                        results['chapter_summaries_path'] = str(chapter_summaries_path)

                # Process Q&A generation if requested
                if options.qa_generation:
                    if not qa_pairs_path.exists() or options.overwrite:
                        logger.info("=== Processing Q&A Generation ===")
                        logger.info("Starting Q&A generation...")
                        
                        # Initialize qa_pairs list if not present
                        if not context.qa_pairs:
                            context.qa_pairs = []
                            
                        # Process Q&A generation
                        for stage in self.stages['qa']:
                            if isinstance(stage, QAGenerator):
                                try:
                                    if stage.validate_dependencies(context):
                                        context = stage.process(context)
                                        logger.info("Q&A generation completed")
                                        # Save Q&A pairs
                                        if context.qa_pairs:
                                            with open(qa_pairs_path, 'w') as f:
                                                json.dump(context.qa_pairs, f, indent=2)
                                            results['qa_pairs_path'] = str(qa_pairs_path)
                                            logger.info(f"Saved {len(context.qa_pairs)} Q&A pairs to {qa_pairs_path}")
                                except Exception as e:
                                    logger.error(f"Failed to generate Q&A pairs: {str(e)}")
                    else:
                        logger.info("SKIPPING: Q&A pairs already exist and overwrite is disabled")
                        results['qa_pairs_path'] = str(qa_pairs_path)

            # Process overview if requested
            if options.overview and transcript_path:
                if not overview_path.exists() or options.overwrite:
                    logger.info("=== Processing Overview ===")
                    logger.info("Starting overview generation...")
                    
                    # Run overview generation
                    for stage in self.stages['overview']:
                        if isinstance(stage, OverviewGenerator):
                            if stage.validate_dependencies(context):
                                context = stage.process(context)
                                logger.info("Overview generation completed")
                                if context.overview:
                                    # Save overview
                                    with open(overview_path, 'w') as f:
                                        json.dump(context.overview, f, indent=2)
                                    results['overview_path'] = str(overview_path)
                                    logger.info(f"Saved overview to {overview_path}")
                                else:
                                    logger.warning("No overview was generated")
                else:
                    logger.info("SKIPPING: Overview already exists and overwrite is disabled")
                    results['overview_path'] = str(overview_path)

            logger.info("=== Content Processing Complete ===")
            logger.info(f"Final results: {results}")
            return results
            
        except Exception as e:
            logger.error(f"Content processing failed: {str(e)}")
            raise
