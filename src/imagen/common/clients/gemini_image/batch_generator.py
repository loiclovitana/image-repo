import asyncio
import json
from base64 import b64decode
from logging import getLogger
from typing import Any

from google import genai
from google.genai import types
from pydantic import BaseModel

from imagen.common.clients.gemini_image.image_generator import (
    build_client,
    build_config,
)
from imagen.common.clients.gemini_image.settings import GeminiSettings

logger = getLogger(__name__)

FINISHED_STATES = {
    "JOB_STATE_SUCCEEDED",
    "JOB_STATE_FAILED",
    "JOB_STATE_CANCELLED",
    "JOB_STATE_EXPIRED",
}
SUCCEEDED_STATE = "JOB_STATE_SUCCEEDED"


class BatchImageResponse(BaseModel):
    image: bytes | None = None
    error: str | None = None


class BatchImageResult(BaseModel):
    state: str
    finished: bool
    responses: list[BatchImageResponse] = []


class BatchImageGenerator:
    """Gemini batch mode: half the interactive price, asynchronous completion.

    Responses are positional: `responses[i]` corresponds to the i-th prompt
    passed to `submit`, which is how the caller maps them back to object ids.
    """

    def __init__(self, settings: GeminiSettings, system_prompt: str) -> None:
        self._settings = settings
        self._system_prompt = system_prompt
        self._client: genai.Client | None = None

    def _get_client(self) -> genai.Client:
        if self._client is None:
            self._client = build_client(self._settings)
        return self._client

    def _submit_sync(self, prompts: list[str], display_name: str) -> str:
        config = build_config(self._settings, self._system_prompt)
        requests = [
            types.InlinedRequest(
                contents=[
                    types.Content(
                        role="user", parts=[types.Part.from_text(text=prompt)]
                    )
                ],
                config=config,
            )
            for prompt in prompts
        ]
        job = self._get_client().batches.create(
            model=self._settings.model,
            src=requests,
            config={"display_name": display_name},
        )
        if job.name is None:
            raise RuntimeError("Gemini batch job was created without a name")
        return job.name

    async def submit(self, prompts: list[str], display_name: str) -> str:
        job_name = await asyncio.to_thread(self._submit_sync, prompts, display_name)
        logger.info(f"Submitted batch job {job_name} with {len(prompts)} prompts")
        return job_name

    def _extract_inline_image(
        self, response: types.GenerateContentResponse | None
    ) -> bytes | None:
        if response is None or not response.candidates:
            return None
        content = response.candidates[0].content
        if content is None or content.parts is None:
            return None
        for part in content.parts:
            if part.inline_data and part.inline_data.data:
                return part.inline_data.data
        return None

    def _extract_json_image(self, response: dict[str, Any]) -> bytes | None:
        candidates = response.get("candidates") or []
        if not candidates:
            return None
        parts = (candidates[0].get("content") or {}).get("parts") or []
        for part in parts:
            inline_data = part.get("inlineData") or part.get("inline_data") or {}
            data = inline_data.get("data")
            if data:
                return b64decode(data)
        return None

    def _parse_inlined(
        self, inlined_responses: list[types.InlinedResponse]
    ) -> list[BatchImageResponse]:
        responses: list[BatchImageResponse] = []
        for inlined in inlined_responses:
            if inlined.error is not None:
                responses.append(BatchImageResponse(error=str(inlined.error)))
                continue
            image = self._extract_inline_image(inlined.response)
            responses.append(
                BatchImageResponse(
                    image=image,
                    error=None if image else "no image in response",
                )
            )
        return responses

    def _parse_jsonl(self, content: bytes) -> list[BatchImageResponse]:
        responses: list[BatchImageResponse] = []
        for line in content.decode("utf-8").splitlines():
            if not line.strip():
                continue
            parsed = json.loads(line)
            if parsed.get("error"):
                responses.append(BatchImageResponse(error=str(parsed["error"])))
                continue
            image = self._extract_json_image(parsed.get("response") or {})
            responses.append(
                BatchImageResponse(
                    image=image,
                    error=None if image else "no image in response",
                )
            )
        return responses

    def _result_sync(self, job_name: str) -> BatchImageResult:
        client = self._get_client()
        job = client.batches.get(name=job_name)
        state = job.state.name if job.state is not None else "JOB_STATE_UNSPECIFIED"
        if state not in FINISHED_STATES:
            return BatchImageResult(state=state, finished=False)
        if state != SUCCEEDED_STATE:
            return BatchImageResult(state=state, finished=True)

        if job.dest is None:
            return BatchImageResult(state=state, finished=True)
        if job.dest.inlined_responses:
            return BatchImageResult(
                state=state,
                finished=True,
                responses=self._parse_inlined(job.dest.inlined_responses),
            )
        if job.dest.file_name:
            content = client.files.download(file=job.dest.file_name)
            return BatchImageResult(
                state=state,
                finished=True,
                responses=self._parse_jsonl(content),
            )
        return BatchImageResult(state=state, finished=True)

    async def result(self, job_name: str) -> BatchImageResult:
        return await asyncio.to_thread(self._result_sync, job_name)
