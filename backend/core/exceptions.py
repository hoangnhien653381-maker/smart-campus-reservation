from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler


class FunctionalException(Exception):
    def __init__(self, message, status_code=status.HTTP_409_CONFLICT):
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class SystemException(Exception):
    def __init__(self, message="Dịch vụ đang tạm thời không khả dụng."):
        self.message = message
        self.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        super().__init__(message)


def custom_exception_handler(exc, context):
    if isinstance(exc, (FunctionalException, SystemException)):
        return Response(
            {"error": {"message": exc.message, "code": exc.status_code}},
            status=exc.status_code,
        )
    response = exception_handler(exc, context)
    if response is not None:
        detail = response.data.get("detail", response.data) if isinstance(response.data, dict) else response.data
        response.data = {"error": {"message": str(detail), "code": response.status_code}}
    return response
