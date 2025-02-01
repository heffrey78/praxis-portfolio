from typing import Dict, List, Tuple
from ..plugin_base import PluginBase
import json

class TextCategorizerPlugin(PluginBase):
    """Categorizes text into predefined categories."""
    
    requirements = ["input_text"]
    outputs = ["text_categories", "category_confidence_scores"]
    INPUT_TYPES = {"text"}
    OUTPUT_TYPES = {"categories", "confidence_scores"}
    TYPE_DESCRIPTIONS = {
        "text": "Raw text content to analyze",
        "categories": "List of identified content categories",
        "confidence_scores": "Confidence scores for each category"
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

    def _build_categorization_prompt(self, text: str) -> str:
        """Build the prompt for text categorization."""
        categories_desc = "\n".join([f"- {k}: {v}" for k, v in self.CATEGORIES.items()])
        
        return f"""Analyze the following text and categorize it into one or more of these categories:

{categories_desc}

For each applicable category, provide a confidence score between 0 and 1.
Format your response as a JSON object with categories as keys and confidence scores as values.
Only include categories with confidence scores > 0.3.

Text to analyze:
{text}

Response format example:
{{"informational": 0.8, "technical": 0.6}}"""

    def _parse_categorization_response(self, response: Dict) -> Tuple[List[str], Dict[str, float]]:
        """Parse the AI provider response into categories and scores."""
        try:
            # Extract the JSON from the response
            result = json.loads(response.choices[0].message.content)
            
            # Sort categories by confidence score
            sorted_categories = sorted(
                result.items(), 
                key=lambda x: x[1], 
                reverse=True
            )
            
            # Split into separate lists
            categories = [cat for cat, _ in sorted_categories]
            scores = dict(sorted_categories)
            
            return categories, scores
            
        except (json.JSONDecodeError, KeyError) as e:
            self.logger.error(f"Error parsing categorization response: {e}")
            return [], {}

    async def run(self, context):
        """Execute the text categorization."""
        text = context["input_text"]
        
        # Use AI provider to categorize text
        prompt = self._build_categorization_prompt(text)
        response = await self.chat(
            context,
            messages=[
                {"role": "system", "content": "You are a text classification expert."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            response_format={"type": "json_object"}
        )
        
        # Process and structure the results
        categories, scores = self._parse_categorization_response(response)
        
        # Store results in context and as artifacts
        context["text_categories"] = categories
        context["category_confidence_scores"] = scores
        
        # Save results as artifacts
        await context.artifact_manager.save_artifact(
            task_id=context.task_id,
            filename="categories.json",
            content={"categories": categories, "confidence_scores": scores}
        )
