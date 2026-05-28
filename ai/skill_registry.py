"""
ai/skill_registry.py — AI Bravo Skill System

Inspired by the obsidian-skills specification.
Provides a modular registry for AI brains, allowing them to be discovered,
toggled, and monitored (health, latency, dependencies).
"""

import time
import logging
import threading
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field

log = logging.getLogger("SkillRegistry")


@dataclass
class AgentSkill:
    name: str
    label: str
    description: str
    version: str = "1.0.0"
    enabled: bool = True
    health: str = "healthy"  # healthy | degraded | offline
    last_run: float = 0.0
    avg_latency_us: float = 0.0
    dependencies: List[str] = field(default_factory=list)
    config: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Converts the AgentSkill instance into a serializable dictionary."""
        return {
            "name": self.name,
            "label": self.label,
            "description": self.description,
            "version": self.version,
            "enabled": self.enabled,
            "health": self.health,
            "last_run": self.last_run,
            "avg_latency_us": self.avg_latency_us,
        }


class SkillRegistry:
    """
    Registry for all AI capabilities (brains, monitors, agents).

    Provides thread-safe registration, toggling, and health monitoring
    for independent AI sub-components.
    """

    def __init__(self) -> None:
        self._skills: Dict[str, AgentSkill] = {}
        self._lock = threading.RLock()
        log.info("SkillRegistry initialized")

    def register(self, skill: AgentSkill) -> None:
        """
        Registers a new skill in the system.

        Parameters
        ----------
        skill : AgentSkill
            The skill to register.
        """
        with self._lock:
            self._skills[skill.name] = skill
            log.debug(f"Registered skill: {skill.name}")

    def get_skill(self, name: str) -> Optional[AgentSkill]:
        """Retrieves a skill by name."""
        with self._lock:
            return self._skills.get(name)

    def toggle(self, name: str, enabled: bool) -> bool:
        """Enables or disables a specific skill."""
        with self._lock:
            if name in self._skills:
                self._skills[name].enabled = enabled
                log.info(f"Skill '{name}' {'enabled' if enabled else 'disabled'}")
                return True
            return False

    def record_run(self, name: str, latency_us: float, success: bool = True) -> None:
        """
        Records an execution run for a skill to calculate rolling average latency
        and update health status.

        Parameters
        ----------
        name : str
            The name of the skill.
        latency_us : float
            Execution latency in microseconds.
        success : bool
            Whether the execution completed without unhandled exceptions.
        """
        with self._lock:
            if name in self._skills:
                skill = self._skills[name]
                skill.last_run = time.time()
                # Simple moving average for latency
                if skill.avg_latency_us == 0:
                    skill.avg_latency_us = latency_us
                else:
                    skill.avg_latency_us = (skill.avg_latency_us * 0.9) + (
                        latency_us * 0.1
                    )

                skill.health = "healthy" if success else "degraded"

    def get_health_report(self) -> Dict[str, Dict[str, Any]]:
        """Returns the health status of all registered skills."""
        with self._lock:
            return {name: skill.to_dict() for name, skill in self._skills.items()}

    def get_skill_context(self) -> str:
        """Builds a context string of active skills for the LLM."""
        with self._lock:
            active_skills = [
                s for s in self._skills.values() if s.enabled and s.health != "offline"
            ]

        if not active_skills:
            return "No specialized skills currently active."

        lines = ["━━━ ACTIVE AI SKILLS ━━━"]
        for s in active_skills:
            status = f"[{s.health.upper()}]"
            lines.append(f"  • {s.name} {status}: {s.description}")

        return "\n".join(lines)
