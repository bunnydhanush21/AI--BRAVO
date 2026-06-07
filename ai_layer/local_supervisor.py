import os
import json
import logging
import aiohttp
import asyncio
from typing import Dict, Any, Optional

log = logging.getLogger("LocalSupervisor")

class LocalSupervisor:
    """
    AAMIES Local-First Routing Engine.
    Routes tasks to the most cost-effective and capable model:
    - Tier 1: Local Swarm (Ollama / MLX) - Cheap, always-on (Parsing, Summaries)
    - Tier 2: Gemini Escalation - Multimodal, OCR, ambiguous signals
    - Tier 3: Claude Control Plane - High-value reasoning, Risk, Portfolio
    """

    def __init__(self):
        self.local_url = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434/api/generate")
        self.local_model = os.getenv("OLLAMA_MODEL", "qwen2.5:3b") # Lightweight default
        
    async def route_task(self, task_type: str, prompt: str, image_bytes: bytes = None) -> str:
        """Intelligently routes the task based on the AAMIES framework rules."""
        
        # ── TIER 3: CLAUDE CONTROL PLANE (High Value) ──
        if task_type in ["portfolio_brain", "risk_governor", "reflection_director", "strategic_council"]:
            log.info(f"Routing {task_type} to Claude (Tier 3)")
            return await self._call_claude(prompt)
            
        # ── TIER 2: GEMINI ESCALATION (Multimodal / Ambiguous) ──
        if task_type in ["ocr", "chart_analysis", "multimodal", "voice_analysis"] or image_bytes:
            log.info(f"Routing {task_type} to Gemini (Tier 2)")
            return await self._call_gemini(prompt, image_bytes)
            
        # ── TIER 1: LOCAL SWARM (Cheap / High Frequency) ──
        log.info(f"Routing {task_type} to Local Swarm: {self.local_model} (Tier 1)")
        try:
            return await self._call_local(prompt)
        except Exception as e:
            log.warning(f"Local swarm failed: {e}. Escalating to Gemini...")
            return await self._call_gemini(prompt)

    async def _call_local(self, prompt: str) -> str:
        """Calls the local Ollama instance."""
        payload = {
            "model": self.local_model,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0.2}
        }
        async with aiohttp.ClientSession() as session:
            async with session.post(self.local_url, json=payload, timeout=30) as response:
                if response.status == 200:
                    data = await response.json()
                    return data.get("response", "")
                else:
                    raise RuntimeError(f"Local LLM Error {response.status}: {await response.text()}")

    async def _call_gemini(self, prompt: str, image_bytes: bytes = None) -> str:
        """Calls Gemini API directly using aiohttp or google SDK."""
        from google import genai
        client = genai.Client(api_key=os.getenv("GOOGLE_API_KEY"))
        
        contents = [prompt]
        if image_bytes:
            # Handle multimodal
            from google.genai import types
            contents.append(types.Part.from_bytes(data=image_bytes, mime_type="image/jpeg"))
            
        response = await asyncio.to_thread(
            client.models.generate_content,
            model="gemini-2.5-pro",
            contents=contents
        )
        return response.text

    async def _call_claude(self, prompt: str) -> str:
        """Calls Anthropic API directly."""
        import anthropic
        client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
        response = await asyncio.to_thread(
            client.messages.create,
            model="claude-3-5-sonnet-20241022",
            max_tokens=4096,
            messages=[{"role": "user", "content": prompt}]
        )
        return response.content[0].text
