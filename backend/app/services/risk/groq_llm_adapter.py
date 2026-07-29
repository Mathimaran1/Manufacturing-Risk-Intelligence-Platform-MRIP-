# ==============================================================================
# MRIP - Groq LLM API Adapter (Qwen Model Integration & DuckDB Cache)
# Purpose: Sends supply chain context prompts to Groq API using the official
#          Groq SDK and selected model (qwen/qwen3.6-27b).
#          Uses DuckDB for instant <1ms prompt-response caching.
# ==============================================================================

import os
from typing import Dict, Any, Optional, List
from groq import Groq
from app.config import get_settings
from app.services.cache import (
    get_cached_llm_response_from_duckdb,
    save_llm_response_to_duckdb
)


def call_groq_llm(
    system_prompt: str,
    user_question: str,
    chat_history: Optional[List[Dict[str, str]]] = None,
    model: Optional[str] = None
) -> str:
    """
    Step 1: Checks DuckDB cache for previously answered identical prompts (<1ms lookup).
    Step 2: Initializes official Groq Python client.
    Step 3: Sends system prompt + chat history + user question to Groq API (Qwen model).
    Step 4: Saves response to DuckDB cache for future sub-millisecond retrieval.
    """
    # Step A: Check DuckDB Cache first (only if no active multi-turn chat history is present)
    if not chat_history:
        cached_answer = get_cached_llm_response_from_duckdb(system_prompt, user_question)
        if cached_answer:
            return cached_answer

    settings = get_settings()
    api_key = settings.GROQ_API_KEY.strip()
    selected_model = model or settings.GROQ_MODEL or "qwen/qwen3.6-27b"

    # Step B: Return fallback if Groq API Key is missing
    if not api_key:
        return ""

    try:
        # Step C: Initialize Groq Client
        client = Groq(api_key=api_key)

        # Step D: Build conversation messages starting with System Prompt
        messages = [{"role": "system", "content": system_prompt}]

        # Step E: Append past conversation history for multi-turn dialogue
        if chat_history:
            for msg in chat_history:
                messages.append({"role": msg["role"], "content": msg["content"]})

        # Step F: Append current user question
        messages.append({"role": "user", "content": user_question})

        # Step G: Call Groq Chat Completions API with Qwen parameters
        completion = client.chat.completions.create(
            model=selected_model,
            messages=messages,
            temperature=0.6,
            max_completion_tokens=2048,
            top_p=0.95
        )

        answer = completion.choices[0].message.content
        if answer:
            answer = answer.strip()
            # Clean reasoning tags if model outputs <think> sections
            if "<think>" in answer and "</think>" in answer:
                answer = answer.split("</think>")[-1].strip()

            # Sanitize unprintable Windows Unicode / emojis for console hygiene
            answer = answer.encode("ascii", "ignore").decode("ascii").strip()

            # Step H: Cache answer in DuckDB for future instant queries
            if not chat_history and answer:
                save_llm_response_to_duckdb(system_prompt, user_question, answer)

            return answer
        return ""

    except Exception as e:
        print(f"Groq API Notice: {e}")
        return ""
