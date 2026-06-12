import random
import string

from fastapi import HTTPException
from sqlalchemy.orm import Session

from models import Url


def generate_short_code(length: int = 6) -> str:
    alphabet = string.ascii_letters + string.digits
    return "".join(random.choices(alphabet, k=length))


def create_unique_short_code(db: Session, length: int = 6, max_attempts: int = 10) -> str:
    for _ in range(max_attempts):
        short_code = generate_short_code(length)
        exists = db.query(Url.id).filter(Url.short_code == short_code).first()
        if not exists:
            return short_code

    raise HTTPException(
        status_code=500,
        detail="Could not generate a unique short code",
    )
