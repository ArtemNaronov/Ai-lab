"""Deterministic schedule engine — no AI."""

import logging
from datetime import datetime, timedelta

from app.schemas.schedule import ScheduleRequest, ScheduleResponse, ScheduleSlot

logger = logging.getLogger(__name__)


def _parse_start_time(value: str) -> datetime:
    for fmt in ("%H:%M", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M"):
        try:
            parsed = datetime.strptime(value, fmt)
            return parsed.replace(year=datetime.now().year, month=1, day=1)
        except ValueError:
            continue
    raise ValueError(f"Неподдерживаемый формат времени начала: {value}")


def generate_schedule(request: ScheduleRequest) -> ScheduleResponse:
    logger.info(
        "Generating schedule: animals=%s interval=%s",
        request.animals_count,
        request.interval_minutes,
    )

    current = _parse_start_time(request.start_time)
    breaks_by_animal = {b.after_animal: b.duration_minutes for b in request.breaks}
    slots: list[ScheduleSlot] = []

    for index in range(1, request.animals_count + 1):
        slots.append(
            ScheduleSlot(
                animal_index=index,
                scheduled_at=current.strftime("%H:%M"),
            ),
        )
        current += timedelta(minutes=request.interval_minutes)
        if index in breaks_by_animal:
            current += timedelta(minutes=breaks_by_animal[index])

    return ScheduleResponse(slots=slots)
