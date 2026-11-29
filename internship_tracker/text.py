"""Text normalization for English and French posting evidence."""

import unicodedata


def fold(text):
    """Fold case and French accents while preserving match offsets."""
    return "".join(
        unicodedata.normalize("NFD", char.lower())[0].replace("’", "'")
        for char in text
    )


def compact(text):
    return " ".join(text.split())
