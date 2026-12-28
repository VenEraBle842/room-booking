class DomainError(Exception):
    def __init__(self, code: str, message: str, field: str | None = None):
        super().__init__(message)
        self.code = code
        self.details = (
            []
            if field is None
            else [{"field": field, "issue": "business_rule", "message": message}]
        )


class Conflict(DomainError):
    pass


class InvalidData(DomainError):
    def __init__(self, field, message, code="VALIDATION_ERROR"):
        super().__init__(code, message, field)


class Unauthorized(DomainError):
    def __init__(self):
        super().__init__("UNAUTHORIZED", "Неверные учетные данные или токен")


class Forbidden(DomainError):
    def __init__(self):
        super().__init__("FORBIDDEN", "Недостаточно прав для операции")


class NotFound(DomainError):
    def __init__(self):
        super().__init__("NOT_FOUND", "Объект не найден")
