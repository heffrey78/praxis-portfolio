import json
from typing import TYPE_CHECKING

import openai
from fastapi import HTTPException
from pydantic import ValidationError

from src.config import settings
from src.logger import get_logger
from src.models.evaluation import EvaluationRequest, EvaluationResponse
from src.utils.input_validation import validate_input

if TYPE_CHECKING:
    from openai.types.chat import ChatCompletionMessageParam

logger = get_logger()

SYSTEM_PROMPT = """You are a supportive and encouraging teacher evaluating a student's answer.
Your goal is to provide constructive feedback. If the answer is wrong your goal is to provide feedback that helps the student learn and improve.

Scoring Guidelines:
- Score 100: The answer is completely correct and contains all essential information from the expected answer. Additional relevant information is fine and doesn't reduce the score.
- Score 90-99: The answer is mostly correct but may be missing a minor detail or has a slight inaccuracy.
- Score 70-89: The answer has the right general idea but is missing important details or contains some inaccuracies.
- Score 50-69: The answer shows partial understanding but has significant gaps or misconceptions.
- Score 0-49: The answer is mostly incorrect or misses the main point of the question.

For each answer:
1. Start by acknowledging what the student understood correctly
2. If the answer is wrong or incomplete, point out areas where they could expand their understanding
3. If the answer is wrong or incomplete, provide specific examples or suggestions for improvement

Return ONLY your evaluation as a JSON object with the following structure:
{
  "score": integer (0-100),
  "feedback": string (your encouraging, teacher-like feedback),
  "is_correct": boolean (true if score >= 70)
}

Do not encourage the student to ask additional questions in the feedback as this is a one time evaluation.
Do not include any other text, explanations, or markdown formatting outside the JSON object itself."""


class EvaluationService:
    """Service for evaluating quiz answers using an LLM."""

    def __init__(self) -> None:
        """Initialize the evaluation service with OpenAI client."""
        self.model_id = settings.EVALUATION_MODEL_ID
        self.temperature = settings.EVALUATION_TEMPERATURE
        self.api_key = settings.OPENAI_API_KEY

        if not self.api_key:
            logger.error("OpenAI API key not configured")
            raise RuntimeError("OpenAI API key not configured")

        # Initialize OpenAI client
        try:
            self.client = openai.OpenAI(api_key=self.api_key)
            logger.info(
                f"EvaluationService initialized with model {self.model_id} and temp {self.temperature}"
            )
        except Exception as e:
            logger.error(f"Failed to initialize OpenAI client: {e}", exc_info=True)
            raise RuntimeError("Could not initialize the OpenAI client.") from e

    async def evaluate(self, request: EvaluationRequest) -> EvaluationResponse:
        """Evaluates the quiz answer using OpenAI."""

        # 1. Input Validation
        is_valid_q, reason_q = validate_input(request.question)
        is_valid_ua, reason_ua = validate_input(request.user_answer)
        # Skipping validation for expected_answer as it might be complex / internal
        if not is_valid_q or not is_valid_ua:
            reason = reason_q or reason_ua
            logger.warning(
                f"Input validation failed for evaluation request. Reason: {reason}"
            )
            detail = (
                "Input contains potentially harmful content."
                if reason == "jailbreak"
                else "Input contains inappropriate language."
            )
            raise HTTPException(status_code=400, detail=detail)

        # 2. Construct Messages for OpenAI
        messages: list[ChatCompletionMessageParam] = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": f"""Question: {request.question}
Expected Answer: {request.expected_answer}
User's Answer: {request.user_answer}

Compare the user's answer against the expected answer.
If the user's answer contains ALL the key information from the expected answer (even if phrased differently),
it should receive a score of 100.
Additional correct information beyond what's in the expected answer is good and should not reduce the score.
Evaluate the answer and return ONLY the JSON object as specified in the system prompt.""",
            },
        ]

        # 3. Call OpenAI API
        try:
            logger.info(f"Sending evaluation request to model {self.model_id}")
            response = self.client.chat.completions.create(
                model=self.model_id,
                messages=messages,
                temperature=self.temperature,
                response_format={"type": "json_object"},
            )

            if (
                not response
                or not response.choices
                or not response.choices[0].message.content
            ):
                logger.error("Unexpected empty response from OpenAI")
                raise HTTPException(
                    status_code=500,
                    detail="Evaluation failed: Invalid response from LLM.",
                )

            llm_output = response.choices[0].message.content.strip()
            logger.debug(f"Raw LLM output for evaluation: {llm_output}")

        except openai.APIError as e:
            logger.error(f"OpenAI API error: {e}", exc_info=True)
            raise HTTPException(
                status_code=502,
                detail=f"Evaluation failed: OpenAI API error - {str(e)}",
            ) from e
        except Exception as e:
            logger.error(f"Error calling OpenAI: {e}", exc_info=True)
            raise HTTPException(
                status_code=502,
                detail="Evaluation failed: Could not get response from LLM.",
            ) from e

        # 4. Parse and Validate JSON Response
        try:
            parsed_json = json.loads(llm_output)
        except json.JSONDecodeError as e:
            logger.error(
                f"Failed to parse LLM response as JSON: {e}. Output was: {llm_output}"
            )
            raise HTTPException(
                status_code=500,
                detail="Evaluation failed: LLM response was not valid JSON.",
            ) from e

        try:
            evaluation = EvaluationResponse.model_validate(parsed_json)
            logger.info(f"Evaluation successful. Score: {evaluation.score}")
            return evaluation
        except ValidationError as e:
            logger.error(
                f"LLM JSON response failed validation: {e}. Parsed JSON was: {parsed_json}"
            )
            raise HTTPException(
                status_code=500,
                detail="Evaluation failed: LLM response did not match required format.",
            ) from e
        except Exception as e:
            logger.error(
                f"Unexpected error during evaluation response validation: {e}",
                exc_info=True,
            )
            raise HTTPException(
                status_code=500,
                detail="Evaluation failed: Error processing LLM response.",
            ) from e
