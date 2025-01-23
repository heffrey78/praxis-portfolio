from typing import Dict, Any, List
import json
import logging
import asyncio
from ..plugin_base import PluginBase
from ..context import AVCTContext
from ..openai_client import OpenAIClient

logger = logging.getLogger(__name__)

class ContentQAPlugin(PluginBase):
    def __init__(self, openai_client: OpenAIClient):
        self.openai_client = openai_client
        self.logger = logging.getLogger(__name__)

    async def _generate_qa_for_chapter(self, chapter: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Generate Q&A pairs for a single chapter."""
        chapter_title = chapter.get('title', '')
        chapter_text = chapter.get('text', '')
        
        if not chapter_text:
            return []

        prompt = f"""You are an expert question generator designed to help learners recall and apply concepts.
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
]"""

        try:
            response = await self.openai_client.achat(
                messages=[
                    {"role": "system", "content": "You are a precise and knowledgeable assistant specializing in generating educational questions. You MUST return ONLY valid JSON with NO additional text."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                response_format={"type": "json_object"}
            )
            
            if response and "content" in response:
                try:
                    parsed_response = json.loads(response["content"])
                    # Handle both array and object responses
                    chapter_qa = parsed_response if isinstance(parsed_response, list) else parsed_response.get("questions", [])
                    
                    if not chapter_qa:
                        return []
                    
                    # Add chapter metadata
                    for qa in chapter_qa:
                        qa['chapter_title'] = chapter_title
                        qa['chapter_start'] = chapter.get('start', 0)
                    
                    return chapter_qa
                    
                except (json.JSONDecodeError, KeyError):
                    return []
            return []
            
        except Exception as e:
            self.logger.error(f"Failed to generate Q&A for chapter {chapter_title}: {str(e)}")
            return []

    async def _process_chapters_parallel(self, chapters: List[Dict[str, Any]], existing_qa: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Process all chapters in parallel."""
        tasks = []
        for chapter in chapters:
            # Skip if we already have Q&A pairs for this chapter
            chapter_title = chapter.get('title', '')
            if any(qa['chapter_title'] == chapter_title for qa in existing_qa):
                continue
            
            tasks.append(self._generate_qa_for_chapter(chapter))
        
        if not tasks:
            return []
            
        # Run all tasks concurrently
        results = await asyncio.gather(*tasks)
        # Flatten results list and filter out empty results
        return [qa for chapter_qas in results for qa in chapter_qas if qa]

    async def run(self, context: AVCTContext) -> None:
        # Load chapters
        chapters = context.get("chapters")
        if not chapters:
            raise ValueError("No chapters found")

        # Load existing QA pairs if any
        existing_qa = context.get("qa_pairs", [])

        # Generate new QA pairs
        new_qa_pairs = await self._process_chapters_parallel(chapters, existing_qa)
        
        # Combine existing and new QA pairs
        qa_pairs = existing_qa + new_qa_pairs

        # Save QA pairs
        if qa_pairs:
            context["qa_pairs"] = qa_pairs
            context.save_artifact("qa_pairs.json", json.dumps(qa_pairs, indent=2))
