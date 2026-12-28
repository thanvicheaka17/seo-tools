import random
import re
import string

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import ShortLink

SHORT_CODE_LENGTH = 6
SHORT_CODE_PATTERN = re.compile(rf"^[A-Za-z0-9]{{{SHORT_CODE_LENGTH}}}$")


def is_valid_short_code(value: str) -> bool:
    return bool(SHORT_CODE_PATTERN.match(value))


def generate_short_code(length: int = SHORT_CODE_LENGTH) -> str:
    alphabet = string.ascii_letters + string.digits
    return "".join(random.choices(alphabet, k=length))


def create_unique_short_code(
    db: Session, length: int = SHORT_CODE_LENGTH, max_attempts: int = 10
) -> str:
    for _ in range(max_attempts):
        short_code = generate_short_code(length)
        exists = db.query(ShortLink.id).filter(ShortLink.short_code == short_code).first()
        if not exists:
            return short_code

    raise HTTPException(
        status_code=500,
        detail="Could not generate a unique short code",
    )
