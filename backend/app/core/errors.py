class AppError(Exception):
    """An expected failure. `code` is stable, so the frontend can translate it."""

    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


def not_found(what: str) -> AppError:
    return AppError("not_found", f"{what} was not found.", 404)
