import pytest
from ai.skill_registry import SkillRegistry, AgentSkill

def test_registry_registration():
    registry = SkillRegistry()
    skill = AgentSkill(name="TestBrain", label="Test", description="A test brain")
    
    registry.register(skill)
    
    retrieved = registry.get_skill("TestBrain")
    assert retrieved is not None
    assert retrieved.name == "TestBrain"
    assert retrieved.enabled is True

def test_skill_toggle():
    registry = SkillRegistry()
    skill = AgentSkill(name="ToggleBrain", label="Toggle", description="A toggle brain")
    registry.register(skill)
    
    # Disable
    success = registry.toggle("ToggleBrain", False)
    assert success is True
    assert registry.get_skill("ToggleBrain").enabled is False
    
    # Enable
    registry.toggle("ToggleBrain", True)
    assert registry.get_skill("ToggleBrain").enabled is True

def test_record_run_latency():
    registry = SkillRegistry()
    skill = AgentSkill(name="LatencyBrain", label="Latency", description="Latency test")
    registry.register(skill)
    
    # First run sets the initial baseline
    registry.record_run("LatencyBrain", 1000.0, success=True)
    s = registry.get_skill("LatencyBrain")
    assert s.avg_latency_us == 1000.0
    assert s.health == "healthy"
    
    # Second run calculates EMA (0.9 * 1000 + 0.1 * 2000)
    registry.record_run("LatencyBrain", 2000.0, success=False)
    assert s.avg_latency_us == 1100.0
    assert s.health == "degraded"

def test_context_building():
    registry = SkillRegistry()
    registry.register(AgentSkill(name="Brain1", label="B1", description="Desc1", enabled=True))
    registry.register(AgentSkill(name="Brain2", label="B2", description="Desc2", enabled=False))
    
    ctx = registry.get_skill_context()
    
    assert "Brain1" in ctx
    assert "Desc1" in ctx
    assert "Brain2" not in ctx, "Disabled skills should not appear in context"
