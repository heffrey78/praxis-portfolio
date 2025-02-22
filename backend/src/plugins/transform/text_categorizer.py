from typing import Dict, List, Tuple
from ..plugin_base import PluginBase
import json

class TextCategorizerPlugin(PluginBase):
    """Categorizes text into predefined categories."""
    
    requirements = ["transcript"]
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
        
        # Extract a sample of the text to avoid token limits
        text_sample = "\n".join(text.split("\n")[:10])  # Take first 10 lines as sample
        
        return f"""Analyze the following RSS feed content and categorize it into one or more of these categories:

{categories_desc}

Rules:
1. Provide a confidence score between 0 and 1 for each applicable category
2. Only include categories with confidence scores > 0.3
3. Focus on the overall theme of the content
4. Consider both titles and descriptions in your analysis

Format your response as a JSON object with categories as keys and confidence scores as values.

Sample of content to analyze:
{text_sample}

Response format:
{{"informational": 0.8, "technical": 0.6}}

Ensure you only use the valid categories listed above and return proper numerical scores."""

    def _parse_categorization_response(self, response) -> Tuple[List[str], Dict[str, float]]:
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

    async def run(self, context):
        """Execute the text categorization."""
        text = context["transcript"]
        
        # Use AI provider to categorize text
        prompt = self._build_categorization_prompt(text)
        try:
            response = await self.chat(
                context,
                messages=[
                    {
                        "role": "system", 
                        "content": "You are a text classification expert specializing in categorizing RSS feed content. Always return valid JSON with numerical scores between 0 and 1."
                    },
                    {"role": "user", "content": prompt}
                ],
                temperature=0.2,  # Lower temperature for more consistent categorization
                response_format={"type": "json_object"}
            )
            
            self.logger.info(f"Raw chat response type: {type(response)}")
            self.logger.info(f"Raw chat response: {response}")
            
            # Extract content from response if it's a dict with content field
            if isinstance(response, dict) and "content" in response:
                response = response["content"]
                self.logger.info(f"Extracted content: {response}")
            
            # Process and structure the results
            categories, scores = self._parse_categorization_response(response)
            
        except Exception as e:
            self.logger.error(f"Error during categorization: {str(e)}")
            categories, scores = [], {}
        
        # Store results in context and as artifacts
        context["text_categories"] = categories
        context["category_confidence_scores"] = scores
        
        # Save results as artifacts
        await context.artifact_manager.save_artifact(
            task_id=context.task_id,
            filename="categories.json",
            content={"categories": categories, "confidence_scores": scores}
        )
