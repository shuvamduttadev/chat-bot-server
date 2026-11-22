class ServiceError(Exception):
    def __init__(self, status_code: int, message: str, code: str = "SERVICE_ERROR"):
        self.status_code = status_code
        self.message = message
        self.code = code
        super().__init__(message)
