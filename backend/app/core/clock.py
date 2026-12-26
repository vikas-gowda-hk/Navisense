"""Time helpers. Everything is stored in UTC; road rules use Indian time."""
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")


def utcnow() -> datetime:
    return datetime.now(UTC)


def to_ist(moment: datetime) -> datetime:
    if moment.tzinfo is None:  # a time typed by the user is Indian time
        return moment.replace(tzinfo=IST)
    return moment.astimezone(IST)
