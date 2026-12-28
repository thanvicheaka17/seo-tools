import random
import re
import string

SHORT_CODE_LENGTH = 6
SHORT_CODE_PATTERN = re.compile(rf"^[A-Za-z0-9]{{{SHORT_CODE_LENGTH}}}$")


def is_valid_short_code(value: str) -> bool:
    return bool(SHORT_CODE_PATTERN.match(value))


def generate_short_code(length: int = SHORT_CODE_LENGTH) -> str:
    alphabet = string.ascii_letters + string.digits
    return "".join(random.choices(alphabet, k=length))
