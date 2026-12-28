"""Modelos Pydantic de entrada y salida."""

from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints, model_validator

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Description = Annotated[str, StringConstraints(max_length=2000)]


class Status(StrEnum):
    PENDING = "pending"
    DONE = "done"


class TodoCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Title
    description: Description | None = None


class TodoUpdate(BaseModel):
    """Actualización parcial: solo se modifican los campos enviados."""

    model_config = ConfigDict(extra="forbid")

    title: Title | None = None
    description: Description | None = None
    status: Status | None = None

    @model_validator(mode="after")
    def check_fields(self) -> "TodoUpdate":
        if not self.model_fields_set:
            raise ValueError("Debes enviar al menos un campo para actualizar")
        # description admite null (la borra); title y status no.
        for field in ("title", "status"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"El campo '{field}' no puede ser null")
        return self


class Todo(BaseModel):
    id: int
    title: str
    description: str | None
    status: Status
    created_at: str
