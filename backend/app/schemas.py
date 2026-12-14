from __future__ import annotations
from typing import Optional, Literal
from pydantic import BaseModel, Field, ConfigDict, field_validator
from datetime import datetime

# --- auth ---
class RegisterIn(BaseModel):
    model_config = ConfigDict(extra='forbid')
    name: str = Field(min_length=1, max_length=80)
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=128)

    @field_validator('name')
    @classmethod
    def name_clean(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError('Name is required.')
        for ch in v:
            if ord(ch) < 32:
                raise ValueError('Name contains invalid characters.')
        return v

    @field_validator('email')
    @classmethod
    def email_clean(cls, v: str) -> str:
        return v.strip().lower()

    @field_validator('password')
    @classmethod
    def password_clean(cls, v: str) -> str:
        if not v.strip():
            raise ValueError('Password cannot be empty.')
        return v

class LoginIn(BaseModel):
    model_config = ConfigDict(extra='forbid')
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)

    @field_validator('email')
    @classmethod
    def email_clean(cls, v: str) -> str:
        return v.strip().lower()

class ProfileUpdateIn(BaseModel):
    model_config = ConfigDict(extra='forbid')
    name: Optional[str] = Field(default=None, min_length=1, max_length=80)
    year: Optional[int] = Field(default=None)
    department: Optional[str] = Field(default=None, max_length=40)
    bio: Optional[str] = Field(default=None, max_length=280)
    skills: Optional[list[str]] = None
    interests: Optional[list[str]] = None

    @field_validator('name')
    @classmethod
    def name_clean(cls, v):
        if v is None: return v
        v = v.strip()
        if not v: raise ValueError('Name is required.')
        return v

    @field_validator('year')
    @classmethod
    def year_ok(cls, v):
        if v is None: return v
        if not isinstance(v, int) or v < 1 or v > 8:
            raise ValueError('Year must be between 1 and 8.')
        return v

    @field_validator('department', 'bio')
    @classmethod
    def trim_nullable(cls, v):
        if v is None: return v
        return v.strip()

    @field_validator('skills')
    @classmethod
    def skills_ok(cls, v):
        if v is None: return v
        if len(v) > 50:
            raise ValueError('At most 50 skills allowed.')
        out = []
        for s in v:
            if not isinstance(s, str):
                raise ValueError('Skill must be a string.')
            s = s.strip()
            if len(s) < 1 or len(s) > 64:
                raise ValueError('Each skill must be 1-64 characters.')
            out.append(s)
        return out

    @field_validator('interests')
    @classmethod
    def interests_ok(cls, v):
        if v is None: return v
        if len(v) > 20:
            raise ValueError('At most 20 interests allowed.')
        out = []
        for s in v:
            if not isinstance(s, str):
                raise ValueError('Interest must be a string.')
            s = s.strip()
            if len(s) < 1 or len(s) > 40:
                raise ValueError('Each interest must be 1-40 characters.')
            out.append(s)
        return out

class SkillAddIn(BaseModel):
    model_config = ConfigDict(extra='forbid')
    skill: str = Field(min_length=1, max_length=64)

    @field_validator('skill')
    @classmethod
    def clean(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError('Skill is required.')
        return v

class DeadlinePatchIn(BaseModel):
    model_config = ConfigDict(extra='forbid')
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    type: Optional[Literal['assignment','exam','application','registration']] = None
    due_at: Optional[datetime] = None
    status: Optional[Literal['open','done','cancelled']] = None
    course_code: Optional[str] = Field(default=None, max_length=20)
    notes: Optional[str] = Field(default=None, max_length=1000)

    @field_validator('title')
    @classmethod
    def title_clean(cls, v):
        if v is None: return v
        v=v.strip()
        if not v: raise ValueError('Title is required.')
        return v

    @field_validator('course_code','notes')
    @classmethod
    def trim(cls, v):
        if v is None: return v
        return v.strip()

class AssistantAskIn(BaseModel):
    model_config = ConfigDict(extra='forbid')
    question: str = Field(min_length=1, max_length=500)

    @field_validator('question')
    @classmethod
    def clean(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError('Question is required.')
        return v
