from rest_framework.exceptions import ValidationError


class ParserError(Exception):
    def __init__(self, message: str) -> None:
        self.message = message


class EmptyListError(ValidationError):
    """The file is an empty JSON list, which is valid for several parsers"""
