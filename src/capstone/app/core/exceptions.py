
class ResourceNotFoundError(Exception):
    pass


class DuplicateResourceError(Exception):
    pass


class BusinessRuleError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        self.status_code = status_code
        super().__init__(message)
