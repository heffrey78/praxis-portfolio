from typing import Dict, Any, List, Optional, cast
from dataclasses import dataclass, field
import json
import logging
import re
from src.plugins.plugin_base import PluginBase
from src.core.context import PipelineContext
from src.core.artifact_manager import ArtifactManager

logger = logging.getLogger(__name__)

@dataclass
class TextCategorizerPluginConfig:
    temperature: float = 0.3
    mock_mode: bool = False

    @classmethod
    def from_dict(cls, config: Optional[Dict[str, Any]] = None) -> 'TextCategorizerPluginConfig':
        if config is None:
            config = {}
        return cls(
            temperature=config.get("temperature", 0.3),
            mock_mode=config.get("mock_mode", False)
        )

class TextCategorizerPlugin(PluginBase):
    """Plugin for categorizing text content using AI.
    
    Requirements:
        - text: Text content to categorize
        
    Outputs:
        - categories: List of identified categories
        - metadata: Additional metadata about the categorization
        
    Config Options:
        - temperature: Temperature for AI API calls (default: 0.3)
        - mock_mode: If True, returns mock categories instead of processing (default: False)
    """
    
    requirements = ["transcript"]
    outputs = ["text_categories", "category_confidence_scores"]
    
    # Data types for dynamic pipeline generation
    INPUT_TYPES = {"text"}  # Text to analyze
    OUTPUT_TYPES = {"categories", "confidence_scores"}  # Produces categories and metadata
    
    # Type descriptions
    TYPE_DESCRIPTIONS = {
        "text": "Text content to categorize",
        "categories": "List of identified categories",
        "metadata": "Additional metadata about the categorization",
        "confidence_scores": "Dictionary mapping categories to confidence scores"
    }

    CATEGORIES = {
        "informational": "Factual content providing information or knowledge",
        "opinion": "Subjective views, beliefs, or judgments",
        "fluff": "Content with little substantive value",
        "marketing": "Promotional or advertising content",
        "learning": "Educational or instructional content",
        "technical": "Technical specifications or documentation",
        "news": "Current events and news reporting",
        "entertainment": "Content meant primarily for entertainment"
    }

    def __init__(
        self,
        artifact_manager: Optional[ArtifactManager] = None,
        config: Optional[Dict[str, Any]] = None,
        provider_manager: Optional[Any] = None
    ) -> None:
        super().__init__(artifact_manager, config, provider_manager)
        self.cfg = TextCategorizerPluginConfig.from_dict(config)

    def _build_categorization_prompt(self, text: str) -> str:
        """Build a prompt for categorizing text."""
        categories_desc = []
        for cat, desc in self.CATEGORIES.items():
            categories_desc.append(f"- {cat}: {desc}")
            
        # Create a sample chunk of text for analysis
        # Limit to 1000 chars if too long
        text_sample = text[:1000] + "..." if len(text) > 1000 else text
        
        # Create the prompt
        return f"""Analyze the following RSS feed content and categorize it into one or more of these categories:

{chr(10).join(categories_desc)}

Rules:
1. Provide a confidence score between 0 and 1 for each applicable category
2. Only include categories with confidence scores > 0.3
3. Focus on the overall theme of the content
4. Consider both titles and descriptions in your analysis

Sample of content to analyze:
{text_sample}

Response format (JSON):
{{"informational": 0.8, "technical": 0.6}}

Ensure you only use the valid categories listed above and return proper numerical scores in valid JSON format."""

    def _parse_categorization_response(self, response: Any) -> tuple[List[str], Dict[str, float]]:
        """Parse the AI provider response into categories and scores."""
        try:
            # Parse response into a dictionary
            result = None
            
            # Special handling for unittest.Mock objects (for testing)
            if hasattr(response, 'choices') and hasattr(response.choices[0], 'message'):
                # Handle OpenAI-style response format used in tests
                content = response.choices[0].message.content
                self.logger.info(f"Extracted content from mock response: {content}")
                try:
                    result = json.loads(content)
                except json.JSONDecodeError as e:
                    self.logger.error(f"Error parsing mock content as JSON: {e}")
                    return [], {}
            # Extract the actual content from the response
            elif isinstance(response, dict):
                if 'content' in response:
                    content = response['content']
                elif 'choices' in response and isinstance(response['choices'], list) and len(response['choices']) > 0:
                    # Handle OpenAI-style response
                    content = response['choices'][0]['message']['content']
                else:
                    content = response
                
                if isinstance(content, str):
                    # Attempt to strip markdown code block fences
                    # Regex to match ```json ... ``` or ``` ... ``` blocks
                    match = re.match(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", content, re.DOTALL | re.IGNORECASE)
                    if match:
                        self.logger.debug(f"Stripped markdown code block from AI response. Original: '{content}', Extracted: '{match.group(1)}'")
                        content = match.group(1) # Use the content within the fences
                    
                    try:
                        result = json.loads(content)
                    except json.JSONDecodeError:
                        self.logger.error(f"Extracted string content from dict response is not valid JSON: {content}")
                        return [], {}
                else:
                    result = content
            elif isinstance(response, str):
                content_str = response # Rename to avoid confusion with 'content' var from dict branch
                # Attempt to strip markdown code block fences from direct string response
                match = re.match(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", content_str, re.DOTALL | re.IGNORECASE)
                if match:
                    self.logger.debug(f"Stripped markdown code block from AI string response. Original: '{content_str}', Extracted: '{match.group(1)}'")
                    content_str = match.group(1)
                try:
                    result = json.loads(content_str)
                except json.JSONDecodeError:
                    self.logger.error(f"Error parsing content string as JSON: {content_str}")
                    return [], {}
            else:
                self.logger.error(f"Unexpected response type: {type(response)}")
                return [], {}
            
            # Validate result is a dictionary
            if not isinstance(result, dict):
                self.logger.error(f"Expected dict result, got {type(result)}")
                return [], {}
                
            # Filter out any non-float values
            valid_items = []
            for cat, score in result.items():
                if not isinstance(score, (int, float)):
                    self.logger.error(f"Invalid score type for {cat}: {type(score)}")
                    continue
                try:
                    valid_items.append((cat, float(score)))
                except (ValueError, TypeError) as e:
                    self.logger.error(f"Error converting score for {cat}: {e}")
            
            if not valid_items:
                self.logger.error("No valid category scores found")
                return [], {}
                
            # Sort categories by confidence score
            sorted_categories = sorted(
                valid_items,
                key=lambda x: x[1],
                reverse=True
            )
            
            # Split into separate lists
            categories = [cat for cat, _ in sorted_categories]
            scores = dict(sorted_categories)
            
            return categories, scores
            
        except (json.JSONDecodeError, KeyError, AttributeError) as e:
            self.logger.error(f"Error parsing categorization response: {e}")
            return [], {}

    async def run(self, context: PipelineContext) -> None:
        """Run the text categorization plugin."""
        self.validate_requirements(context)
        
        # Handle both 'text' and 'transcript' for backward compatibility
        if "transcript" in context:
            text = context["transcript"]
        elif "text" in context:
            # Support the text parameter as an alternative
            logger.debug("Using 'text' parameter as fallback. Primary expected parameter is 'transcript'.")
            text = context["text"]
        else:
            # This should not happen due to validate_requirements check
            raise ValueError("Missing required input: transcript")
        
        try:
            logger.info("Starting text categorization...")
            
            # Process text
            if self.cfg.mock_mode:
                categories = ["Mock Category 1", "Mock Category 2"]
                scores = {"Mock Category 1": 0.9, "Mock Category 2": 0.8}
                metadata = {"source": "mock", "confidence": 0.9}
            else:
                categories, scores = await self.process_text(context, text)
                metadata = {"source": "AI", "confidence_scores": scores}
            
            # Update context with results
            context["text_categories"] = categories
            context["category_confidence_scores"] = scores
            context["metadata"] = metadata
            
            # Save categories as artifact
            await context.save_artifact(
                "categories.json",
                json.dumps({
                    "categories": categories,
                    "confidence_scores": scores,
                    "metadata": metadata
                }, indent=2),
                subdir="json"
            )
            
            logger.info(f"Text categorization completed with {len(categories)} categories")
            
        except Exception as e:
            logger.error(f"Failed to process text: {str(e)}")
            raise

    async def process_text(self, context: PipelineContext, text: str) -> tuple[List[str], Dict[str, Any]]:
        """Process text to extract categories."""
        try:
            # Build prompt for categorization
            prompt = self._build_categorization_prompt(text)
            
            # Get categories from AI provider
            response = await self.chat(
                context,
                messages=[
                    {"role": "system", "content": "You are a precise text categorizer that outputs valid JSON."},
                    {"role": "user", "content": prompt}
                ],
                temperature=self.cfg.temperature
            )
            
            # Parse the response
            categories, scores = self._parse_categorization_response(response)
            
            # If no categories found, return defaults
            if not categories:
                self.logger.warning("No valid categories found, returning default values")
                return ["uncategorized"], {"uncategorized": 1.0}
                
            return categories, scores
            
        except Exception as e:
            self.logger.error(f"Error processing text: {str(e)}")
            # Return empty values on error
            return [], {}
