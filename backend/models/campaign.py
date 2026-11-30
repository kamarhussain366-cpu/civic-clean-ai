from typing import Optional
from pydantic import BaseModel


class CampaignBase(BaseModel):
    location: str
    scheduled_date: str
    status: str = "Scheduled"


class CampaignResponse(CampaignBase):
    id: int

    @classmethod
    def from_row(cls, row):
        if not row:
            return None
        return cls(
            id=row["id"],
            location=row["location"],
            scheduled_date=row["scheduled_date"],
            status=row["status"]
        )
