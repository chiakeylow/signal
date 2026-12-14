from pydantic import BaseModel, Field


class PreferencesUpdate(BaseModel):
    interests: list[str] = Field(default_factory=list, max_length=30)


class CollectResult(BaseModel):
    fetched: int
    inserted: int
    sources: list[dict]
