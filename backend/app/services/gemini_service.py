"""
Gemini Conversational LLM Service for MediTra AI.

Handles API key initialization, structured prompt invocation, and response generation.
"""

import os
import logging
from typing import Optional
from app.config import get_settings

logger = logging.getLogger(__name__)

_genai_initialized = False


def _init_genai():
    global _genai_initialized
    if _genai_initialized:
        return True

    settings = get_settings()
    api_key = settings.gemini_api_key or os.environ.get("GEMINI_API_KEY", "")

    if not api_key:
        logger.warning("[Gemini Warning] GEMINI_API_KEY is missing. Gemini LLM will run in offline fallback mode.")
        return False

    try:
        import google.generativeai as genai
        genai.configure(api_key=api_key)
        _genai_initialized = True
        logger.info("[Gemini] Successfully configured google.generativeai SDK.")
        return True
    except Exception as exc:
        logger.error(f"[Gemini Error] Failed to initialize google.generativeai SDK: {exc}")
        return False


async def generate_response_with_gemini(
    prompt: str,
    system_instruction: Optional[str] = None,
    temperature: float = 0.2
) -> str:
    """
    Sends structured prompt to Google Gemini LLM.
    Returns generated response text.
    Handles API errors gracefully.
    """
    if not _init_genai():
        return "I am currently unable to access the Gemini AI service. Please verify your GEMINI_API_KEY configuration."

    try:
        import google.generativeai as genai
        settings = get_settings()
        model_name = settings.gemini_model_name or "gemini-2.5-flash"

        # Initialize generative model
        kwargs = {}
        if system_instruction:
            kwargs["system_instruction"] = system_instruction

        model = genai.GenerativeModel(
            model_name=model_name,
            generation_config=genai.types.GenerationConfig(
                temperature=temperature,
                max_output_tokens=1024,
            ),
            **kwargs
        )

        import asyncio
        for attempt in range(3):
            try:
                response = model.generate_content(prompt)
                if response and response.text:
                    return response.text.strip()
                return "I processed your request, but received an empty response from Gemini AI."
            except Exception as exc:
                exc_str = str(exc)
                if "429" in exc_str and attempt < 2:
                    logger.warning(f"[Gemini 429] Rate limit hit on attempt {attempt+1}. Retrying in 5 seconds...")
                    await asyncio.sleep(5)
                    continue
                raise exc

    except Exception as exc:
        logger.error(f"[Gemini API Error] Exception during content generation: {exc}")
        return f"I encountered an issue connecting to Gemini AI ({str(exc)}). Please try again in a moment."
