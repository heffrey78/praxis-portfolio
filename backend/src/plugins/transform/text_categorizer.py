from typing import Dict, Any, List, Optional, cast
from dataclasses import dataclass, field
import json
import logging
from src.plugins.plugin_base import PluginBase
from src.core.context import PraxisContext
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
    
    requirements = ["text"]
    outputs = ["categories", "metadata"]
    
    # Data types for dynamic pipeline generation
    INPUT_TYPES = {"text"}  # Text to analyze
    OUTPUT_TYPES = {"categories", "metadata"}  # Produces categories and metadata
    
    # Type descriptions
    TYPE_DESCRIPTIONS = {
        "text": "Text content to categorize",
        "categories": "List of identified categories",
        "metadata": "Additional metadata about the categorization"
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
        """Build the prompt for text categorization."""
        categories_desc = "\n".join([f"- {k}: {v}" for k, v in self.CATEGORIES.items()])
        
        # Extract a sample of the text to avoid token limits
        text_sample = "\n".join(text.split("\n")[:10])  # Take first 10 lines as sample
        
        return f"""Analyze the following RSS feed content and categorize it into one or more of these categories:

{categories_desc}

Rules:
1. Provide a confidence score between 0 and 1 for each applicable category
2. Only include categories with confidence scores > 0.3
3. Focus on the overall theme of the content
4. Consider both titles and descriptions in your analysis

Sample of content to analyze:
{text_sample}

Response format:
{{"informational": 0.8, "technical": 0.6}}

Ensure you only use the valid categories listed above and return proper numerical scores."""

    def _parse_categorization_response(self, response: Dict[str, Any]) -> tuple[List[str], Dict[str, float]]:
        """Parse the AI provider response into categories and scores."""
        try:
            # Parse response into a dictionary
            result = None
            
            self.logger.info(f"Processing response type: {type(response)}")
            self.logger.info(f"Raw response: {response}")
            
            # Extract the actual content from the response
            if isinstance(response, dict):
                if 'content' in response:
                    content = response['content']
                else:
                    content = response
            elif isinstance(response, str):
                content = response
            else:
                self.logger.error(f"Unexpected response type: {type(response)}")
                return [], {}
            
            # Clean and parse the content
            if isinstance(content, str):
                cleaned_content = content.strip()
                self.logger.info(f"Cleaned content: {cleaned_content}")
                try:
                    result = json.loads(cleaned_content)
                except json.JSONDecodeError as e:
                    self.logger.error(f"Error parsing content as JSON: {e}")
                    return [], {}
            elif isinstance(content, dict):
                result = content
            else:
                self.logger.error(f"Unexpected content type: {type(content)}")
                return [], {}
            
            self.logger.info(f"Parsed result: {result}")
                
            # Validate result is a dictionary mapping categories to float scores
            if not isinstance(result, dict):
                self.logger.error(f"Expected dict result, got {type(result)}")
                return [], {}
                
            # Filter out any non-float values and ensure categories are valid
            valid_items = []
            for cat, score in result.items():
                self.logger.info(f"Processing category {cat} with score {score}")
                if not isinstance(score, (int, float)):
                    self.logger.error(f"Invalid score type for {cat}: {type(score)}")
                    continue
                if cat not in self.CATEGORIES:
                    self.logger.error(f"Invalid category: {cat}")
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

    async def run(self, context: PraxisContext) -> None:
        """Run the text categorization plugin."""
        self.validate_requirements(context)
        
        try:
            logger.info("Starting text categorization...")
            
            # Get text from context
            text = context["text"]
            
            # Process text
            if self.cfg.mock_mode:
                categories = ["Mock Category 1", "Mock Category 2"]
                metadata = {"source": "mock", "confidence": 0.9}
            else:
                categories, scores = await self.process_text(context, text)
                metadata = {"source": "AI", "confidence": 0.9}
            
            # Update context with results
            context["categories"] = categories
            context["metadata"] = metadata
            
            # Save artifacts
            await context.save_artifact(
                "categories.json",
                json.dumps({
                    "categories": categories,
                    "confidence_scores": scores,
                    "metadata": metadata
                }, indent=2)
            )
            
            logger.info(f"Text categorization completed with {len(categories)} categories")
            
        except Exception as e:
            logger.error(f"Text categorization failed: {str(e)}")
            raise

    async def process_text(self, context: PraxisContext, text: str) -> tuple[List[str], Dict[str, Any]]:
        """Process text to extract categories."""
        try:
            response = await self.chat(
                context,
                messages=[
                    {"role": "system", "content": "You are a precise text categorizer. Return your response as a JSON object with 'categories' array and 'metadata' object."},
                    {"role": "user", "content": f"Please categorize this text:\n\n{text}"}
                ],
                temperature=self.cfg.temperature,
                response_format={"type": "json_object"}
            )
            
            if not response or "content" not in response:
                return [], {}
                
            result = json.loads(response["content"])
            return result.get("categories", []), result.get("metadata", {})
            
        except Exception as e:
            logger.error(f"Failed to process text: {e}")
            return [], {"error": str(e)}
