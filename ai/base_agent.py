"""
ai/base_agent.py

Base Sub-Agent class implementing the 5-part loop for Phase 3:
Perceive -> Reason -> Remember -> Attribute -> Improve.
"""
import os
import json
import logging
import asyncio
from typing import Dict, Any

from ai.subagent_memory import SubagentMemory

log = logging.getLogger("SubAgent")

class BaseSubAgent:
    def __init__(self, name: str, atlas_agent=None):
        self.name = name
        self.memory = SubagentMemory(name)
        self.atlas = atlas_agent
        self.agent_prompt = self._load_agent_md()

    def _load_agent_md(self) -> str:
        prompt_path = os.path.join(os.path.dirname(__file__), "agents", self.name, "AGENT.md")
        if os.path.exists(prompt_path):
            with open(prompt_path, "r") as f:
                return f.read()
        return f"You are the {self.name} sub-agent."

    async def perceive(self, **kwargs) -> Dict[str, Any]:
        """Override to fetch typed snapshot with provenance."""
        raise NotImplementedError

    async def reason(self, asset: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """Call LLM with AGENT.md and context, return structured JSON."""
        prompt = (
            f"{self.agent_prompt}\n\n"
            f"--- CONTEXT SNAPSHOT FOR {asset} ---\n"
            f"{json.dumps(context, indent=2)}\n\n"
            f"EVALUATE AND OUTPUT JSON ONLY."
        )

        try:
            raw_response = ""
            if self.atlas:
                raw_response = await asyncio.to_thread(self.atlas._call_llm, prompt)
            else:
                import os
                from openai import AsyncOpenAI
                client = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))
                resp = await client.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=[
                        {"role": "system", "content": "You output strict JSON only."},
                        {"role": "user", "content": prompt}
                    ],
                    response_format={"type": "json_object"}
                )
                raw_response = resp.choices[0].message.content
            
            # Clean JSON if wrapped in markdown
            if "```json" in raw_response:
                raw_response = raw_response.split("```json")[1].split("```")[0].strip()
            elif "```" in raw_response:
                raw_response = raw_response.split("```")[1].split("```")[0].strip()
                
            parsed = json.loads(raw_response)
            
            # 3. Remember
            self.memory.log_prediction(
                asset=asset,
                direction=parsed.get("direction", "flat").lower(),
                conviction=float(parsed.get("conviction", 0.0)),
                horizon_minutes=int(parsed.get("horizon_minutes", 60)),
                thesis=parsed.get("thesis", ""),
                evidence=parsed.get("evidence", [])
            )
            return parsed
        except Exception as e:
            log.error(f"{self.name} reasoning failed: {e}")
            return {"direction": "flat", "conviction": 0.0, "horizon_minutes": 0, "thesis": f"Error: {e}", "evidence": []}
