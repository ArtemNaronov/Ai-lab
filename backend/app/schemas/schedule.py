from pydantic import BaseModel, Field


class ScheduleBreak(BaseModel):
    after_animal: int = Field(ge=0)
    duration_minutes: int = Field(gt=0)


class ScheduleRequest(BaseModel):
    start_time: str = Field(description="ISO time or HH:MM")
    animals_count: int = Field(gt=0)
    interval_minutes: int = Field(gt=0)
    breaks: list[ScheduleBreak] = Field(default_factory=list)


class ScheduleSlot(BaseModel):
    animal_index: int
    scheduled_at: str


class ScheduleResponse(BaseModel):
    slots: list[ScheduleSlot]


class ScheduleExportRequest(BaseModel):
    filename: str = "raspisanie.xlsx"
    slots: list[ScheduleSlot] = Field(min_length=1)
