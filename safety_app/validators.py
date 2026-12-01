"""Server-side input checks. Each returns an error message, or None when valid."""
import math
import re
from datetime import date

from .security import MAX_PASSWORD_BYTES

EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE = re.compile(r"^[0-9]{10}$")
RELATIONSHIPS = ("Mother", "Father", "Sister", "Brother", "Husband", "Partner", "Friend", "Other")


def name_error(name):
    if not 1 <= len(name) <= 100:
        return "Enter a name of 1 to 100 characters."
    return None


def email_error(email):
    if len(email) > 100 or not EMAIL.match(email):
        return "Enter a valid email address."
    return None


def phone_error(phone):
    if not PHONE.match(phone):
        return "Enter a 10 digit mobile number."
    return None


def password_error(password, confirmation):
    if len(password) < 8:
        return "Use at least 8 characters for your password."
    if len(password.encode("utf-8")) > MAX_PASSWORD_BYTES:
        return "That password is too long. Use 72 characters or fewer."
    if password != confirmation:
        return "The two passwords don't match."
    return None


def parse_birth_date(text):
    try:
        born = date.fromisoformat(text)
    except ValueError:
        return None
    today = date.today()
    if born > today or born.year < today.year - 120:
        return None
    return born


def age_on(born, today):
    return today.year - born.year - ((today.month, today.day) < (born.month, born.day))


def parse_location(data):
    """Return (latitude, longitude, accuracy), or None if the data is unusable."""
    if not isinstance(data, dict):
        return None
    try:
        latitude = float(data["latitude"])
        longitude = float(data["longitude"])
        accuracy = float(data.get("accuracy", 0))
    except (KeyError, TypeError, ValueError, OverflowError):
        return None
    if not all(math.isfinite(value) for value in (latitude, longitude, accuracy)):
        return None
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180 and 0 <= accuracy <= 10_000_000):
        return None
    return latitude, longitude, accuracy
