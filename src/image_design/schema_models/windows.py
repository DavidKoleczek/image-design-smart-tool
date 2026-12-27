"""Schemas for the Windows tray app IPC bridge and Agent Skill installation."""

from typing import Literal, get_args

from pydantic import BaseModel, Field

# How an agent with a skills folder of its own gets the Agent Skill: a link to the shared copy, or a copy of its own.
SkillMode = Literal["symlink", "copy"]
SKILL_MODES: tuple[SkillMode, ...] = get_args(SkillMode)


class InstalledSkill(BaseModel):
    """The Windows app's Agent Skill, where it is installed."""

    agents: list[str] = Field(description="The agents it is for, as the skills CLI names them")
    mode: SkillMode


class WindowsApp(BaseModel):
    """What the Windows app that started the app's server is like now."""

    version: str
    update: str | None = Field(description="The newer version there is to update to; None when there is none")
    updating: bool
    start_at_sign_in: bool = Field(description="Whether it starts when the person signs in to Windows")
    skill: InstalledSkill | None = Field(default=None, description="None when the Agent Skill is not installed")


class SkillAgent(BaseModel):
    """An agent the skills CLI knows, which the Windows app's Agent Skill can be installed for."""

    id: str
    name: str
    folder: str = Field(description="Where it reads its skills from")
    shares: bool = Field(description="Whether it reads the shared folder, which always has the skill")
    detected: bool = Field(description="Whether it is on this computer")


class SkillAgents(BaseModel):
    """The agents, as the skills CLI lists them."""

    home: str = Field(description="The person's folder, which the agents' folders are in")
    shared: str = Field(description="The shared folder")
    agents: list[SkillAgent]
    installed: list[str] = Field(description="The ids of the agents on this computer that have the skill")
