from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime
from pathlib import Path

import anthropic
from dotenv import load_dotenv

from src.config import LOG_DIR, MAX_RETRIES, MODEL, PROJECT_ROOT

load_dotenv(PROJECT_ROOT / ".env", override=True)

logger = logging.getLogger(__name__)


class BaseAgent:
    def __init__(self, name: str, system_prompt: str, model: str = MODEL):
        self.name = name
        self.system_prompt = system_prompt
        self.model = model
        self.client = anthropic.Anthropic()

    async def run(self, user_message: str, max_tokens: int = 4096) -> str:
        log_entry = {
            "agent": self.name,
            "model": self.model,
            "timestamp": datetime.now().isoformat(),
            "input": user_message[:500],
        }

        for attempt in range(1, MAX_RETRIES + 1):
            try:
                response = await asyncio.to_thread(
                    self.client.messages.create,
                    model=self.model,
                    max_tokens=max_tokens,
                    system=self.system_prompt,
                    messages=[{"role": "user", "content": user_message}],
                )
                text = response.content[0].text
                log_entry["output"] = text[:500]
                log_entry["status"] = "success"
                self._save_log(log_entry)
                return text

            except anthropic.RateLimitError:
                wait = 2 ** attempt
                logger.warning(f"[{self.name}] Rate limit hit, waiting {wait}s (attempt {attempt})")
                await asyncio.sleep(wait)
            except anthropic.APIError as e:
                logger.error(f"[{self.name}] API error: {e} (attempt {attempt})")
                if attempt == MAX_RETRIES:
                    log_entry["status"] = "error"
                    log_entry["error"] = str(e)
                    self._save_log(log_entry)
                    raise
                await asyncio.sleep(1)

        raise RuntimeError(f"[{self.name}] Failed after {MAX_RETRIES} retries")

    def _save_log(self, entry: dict) -> None:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        log_file = LOG_DIR / f"{self.name}_{ts}.json"
        try:
            log_file.write_text(json.dumps(entry, ensure_ascii=False, indent=2))
        except OSError:
            pass
