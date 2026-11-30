from typing import Optional
from pydantic import BaseModel


class UserBase(BaseModel):
    name: str
    email: str
    role: str = "citizen"
    reputation_score: int = 0


class UserCreate(BaseModel):
    name: str
    email: str
    password: str
    role: str = "citizen"


class UserResponse(BaseModel):
    id: int
    name: str
    email: str
    role: str
    reputation_score: int

    @classmethod
    def from_row(cls, row):
        if not row:
            return None
        return cls(
            id=row["id"],
            name=row["name"],
            email=row["email"],
            role=row["role"],
            reputation_score=row["reputation_score"]
        )
