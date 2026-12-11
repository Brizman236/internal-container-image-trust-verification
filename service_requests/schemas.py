"""Modèles Pydantic exposés par l'API publique."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, field_validator

from shared.constants import REQUEST_STATUS_LABELS, REQUEST_TYPE_LABELS


class LoginPayload(BaseModel):
    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=200)

    @field_validator("username")
    @classmethod
    def strip_username(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Le nom d'utilisateur est requis")
        return value


class RequestCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=3, max_length=120)
    type: str
    description: str = Field(min_length=10, max_length=5000)

    @field_validator("type")
    @classmethod
    def validate_type(cls, value: str) -> str:
        if value not in REQUEST_TYPE_LABELS:
            raise ValueError("Type de demande invalide")
        return value


class RequestStatusUpdate(BaseModel):
    status: str

    @field_validator("status")
    @classmethod
    def validate_status(cls, value: str) -> str:
        if value not in REQUEST_STATUS_LABELS:
            raise ValueError("Statut invalide")
        return value
