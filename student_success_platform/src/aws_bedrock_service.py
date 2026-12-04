"""
=============================================================================
AWS BEDROCK & CLOUD AI STREAMING SERVICE (Hardened — P0-10 & P1-11)
=============================================================================
- Configurable Bedrock model ID (`AWS_BEDROCK_MODEL_ID` env, defaulting to
  `us.anthropic.claude-sonnet-4-5-20250929-v1:0`, replacing legacy Claude 3.5).
- Masks student PII (`mask_pii_text` & `pseudonymize_actor`) before EVERY
  outbound cloud LLM API call (India DPDP Act 2023 compliance).
- Preserves SSE token streaming + Flux AI & local synthesis fallbacks.
=============================================================================
"""

import json
import logging
import os
import sys
import time
from typing import Any, Generator, Optional

current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

from auth_service import AuthService
from flux_ai_service import FluxAIService
from platform_config import DEFAULT_AWS_BEDROCK_MODEL, DEFAULT_AWS_REGION
from privacy_guard import mask_pii_text, pseudonymize_actor

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


class AWSBedrockService:
    """Enterprise AI Model Gateway with Streaming, PII Masking & Telemetry."""

    DEFAULT_AWS_MODEL = DEFAULT_AWS_BEDROCK_MODEL
    DEFAULT_REGION = DEFAULT_AWS_REGION

    def __init__(self, region_name: Optional[str] = None, model_id: Optional[str] = None):
        self.region_name = region_name or DEFAULT_AWS_REGION
        self.model_id = model_id or DEFAULT_AWS_BEDROCK_MODEL
        self.flux_ai = FluxAIService()
        self.auth_service = AuthService()
        self.bedrock_runtime: Any = None
        self._init_bedrock_client()

    def _init_bedrock_client(self) -> None:
        try:
            import boto3
            if os.getenv("AWS_ACCESS_KEY_ID") or os.getenv("AWS_PROFILE") or os.path.exists(os.path.expanduser("~/.aws/credentials")):
                self.bedrock_runtime = boto3.client("bedrock-runtime", region_name=self.region_name)
                logger.info(f"AWS Bedrock Runtime client initialized ({self.region_name}, {self.model_id}).")
            else:
                logger.info("No explicit AWS credentials found; Flux AI / local fallback active.")
        except Exception as e:
            logger.info(f"AWS Bedrock client initialization note: {e}. Active gateway: Flux AI.")

    def stream_rag_answer(
        self,
        query: str,
        context: str,
        actor_id: str = "R24EA807",
        course_id: str = "AIML-401",
    ) -> Generator[str, None, None]:
        """Yield SSE token chunks with outbound PII masking."""
        start_time = time.time()
        safe_query = mask_pii_text(query, srn=actor_id)
        safe_context = mask_pii_text(context, srn=actor_id)
        pseudo_actor = pseudonymize_actor(actor_id)

        system_prompt = (
            "You are the REVA University Academic AI Pedagogical Assistant. "
            "Explain concepts clearly, citing syllabus prerequisites and formulas in concise markdown."
        )
        user_prompt = (
            f"Subject: {course_id}\nStudent Query: {safe_query}\n\n"
            f"Context:\n{safe_context}\n\nDeliver a direct, encouraging response:"
        )

        if self.bedrock_runtime:
            try:
                body = json.dumps({
                    "anthropic_version": "bedrock-2023-05-31",
                    "max_tokens": 600,
                    "temperature": 0.3,
                    "system": system_prompt,
                    "messages": [{"role": "user", "content": user_prompt}],
                })
                response = self.bedrock_runtime.invoke_model_with_response_stream(
                    modelId=self.model_id,
                    body=body,
                )
                accumulated_text = []
                for event in response.get("body"):
                    chunk = json.loads(event["chunk"]["bytes"].decode())
                    if chunk.get("type") == "content_block_delta":
                        text_delta = chunk["delta"].get("text", "")
                        accumulated_text.append(text_delta)
                        yield f"data: {json.dumps({'token': text_delta})}\n\n"

                latency = (time.time() - start_time) * 1000
                full_text = "".join(accumulated_text)
                self.auth_service.log_ai_call(
                    actor_id=pseudo_actor,
                    task_type="RAG_STREAM_BEDROCK",
                    model_id=self.model_id,
                    prompt_summary=f"Query: {safe_query[:80]}",
                    input_tokens=len(user_prompt.split()),
                    output_tokens=len(full_text.split()),
                    latency_ms=int(latency),
                    status="SUCCESS",
                )
                yield f"data: {json.dumps({'done': True, 'model': self.model_id, 'latency_ms': int(latency)})}\n\n"
                return
            except Exception as e:
                logger.warning(f"Bedrock invocation fallback: {e}")

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]
        completion = self.flux_ai.chat_completion(messages, model="flux-flash", max_tokens=500)
        full_text = completion.get("content", "")
        used_model = completion.get("model", "flux-flash")
        is_fallback = bool(completion.get("is_fallback", False))

        words = full_text.split(" ")
        for i, word in enumerate(words):
            token = word + (" " if i < len(words) - 1 else "")
            yield f"data: {json.dumps({'token': token})}\n\n"
            time.sleep(0.01)

        latency = (time.time() - start_time) * 1000
        self.auth_service.log_ai_call(
            actor_id=pseudo_actor,
            task_type="RAG_STREAM_FALLBACK" if is_fallback else "RAG_STREAM_FLUX",
            model_id=used_model,
            prompt_summary=f"Query: {safe_query[:80]}",
            input_tokens=len(user_prompt.split()),
            output_tokens=len(words),
            latency_ms=int(latency),
            status="FALLBACK" if is_fallback else "SUCCESS",
        )
        yield f"data: {json.dumps({'done': True, 'model': used_model, 'latency_ms': int(latency), 'pii_masked': True})}\n\n"
