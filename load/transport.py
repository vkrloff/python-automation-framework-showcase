"""Sends the framework's API requests through Locust, so that they are measured."""

from http import HTTPStatus

from locust.clients import HttpSession
from locust.exception import InterruptTaskSet
from requests import Response

from framework.api import HttpRequest, RequestsTransport


class LocustTransport(RequestsTransport):
    """Records every request under its path template and creates no Allure output."""

    def __init__(self, session: HttpSession) -> None:
        super().__init__(session)
        self._http = session

    def send(self, request: HttpRequest) -> Response:
        """Send and record; a failed request ends the scenario's current iteration.

        Locust has already counted the failure, and the next steps depend on this response.
        Interrupting, instead of letting the client raise, keeps one failure from being reported
        a second time as an unexpected error.
        """
        response = self._http.request(
            request.method,
            request.url,
            name=request.name,
            headers=request.headers,
            data=request.data,
            params=request.params,
            timeout=request.timeout,
        )
        # Status 0 is Locust's answer to a connection error or a timeout.
        if not 0 < response.status_code < HTTPStatus.BAD_REQUEST:
            raise InterruptTaskSet(reschedule=False)  # the user pauses before it starts again
        return response
