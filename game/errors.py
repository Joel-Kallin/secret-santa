"""The one error the rules raise."""


class RuleError(Exception):
    """A move the rules do not allow. The message is shown to the person who tried it."""


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuleError(message)
