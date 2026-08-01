import logging
import time
from uuid import uuid4

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.logging import bind_request_id, reset_request_id


logger = logging.getLogger("app.access")


class RequestContextMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = str(uuid4())
        scope.setdefault("state", {})["request_id"] = request_id
        started_at = time.perf_counter()
        status_code = 500

        async def send_with_context(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
                headers = list(message.get("headers", []))
                if not any(name.lower() == b"x-request-id" for name, _ in headers):
                    headers.append((b"x-request-id", request_id.encode("ascii")))
                message["headers"] = headers
            await send(message)

        token = bind_request_id(request_id)
        try:
            await self.app(scope, receive, send_with_context)
        except Exception:
            logger.error(
                "Unhandled request error",
                extra={"error_category": "INTERNAL_ERROR"},
            )
            raise
        finally:
            processing_ms = round((time.perf_counter() - started_at) * 1000)
            logger.info(
                "Request completed",
                extra={
                    "request_id": request_id,
                    "route": scope.get("path"),
                    "method": scope.get("method"),
                    "status_code": status_code,
                    "processing_ms": processing_ms,
                },
            )
            reset_request_id(token)
