"""The panel's HTTP API. Formats: contracts/README.md, section 3."""

import hmac
from collections.abc import Iterable
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Query
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from agentgate import contract as c
from agentgate.gate import ApprovalNotPending, Gate

MESSAGES = {
    "unauthorized": "Brak tokenu lub nieznany token.",
    "forbidden": "Ten token nie otwiera tego adresu.",
    "not_found": "Nie ma takiego zasobu.",
    "approval_not_pending": "Ta zgoda została już rozpatrzona lub wygasła.",
    "invalid_request": "Zły format danych.",
    "demo_unavailable": "Brak demo/state.py.",
}


def error(status: int, code: str) -> JSONResponse:
    body = c.ApiError(error=c.ErrorBody(code=code, message=MESSAGES.get(code, code)))
    return JSONResponse(body.model_dump(), status)


def matches(token: str, known: Iterable[str]) -> bool:
    return any([hmac.compare_digest(token.encode(), item.encode()) for item in known])


def create_app(gate: Gate, panel_token: str, agent_tokens: dict[str, c.AgentId]) -> FastAPI:
    def panel_only(authorization: Annotated[str, Header()] = "") -> None:
        scheme, _, token = authorization.partition(" ")
        if scheme.lower() == "bearer" and matches(token, [panel_token]):
            return
        if scheme.lower() == "bearer" and matches(token, agent_tokens):
            raise HTTPException(403, "forbidden")
        raise HTTPException(401, "unauthorized")

    app = FastAPI(title="AgentGate", docs_url=None, redoc_url=None, openapi_url=None)
    api = APIRouter(prefix="/api", dependencies=[Depends(panel_only)])

    @app.exception_handler(StarletteHTTPException)
    async def http_error(_, exc: StarletteHTTPException) -> JSONResponse:
        return error(exc.status_code, "not_found" if exc.detail == "Not Found" else str(exc.detail))

    @app.exception_handler(RequestValidationError)
    async def invalid(_, __) -> JSONResponse:
        return error(422, "invalid_request")

    # Every handler is async: they share the event loop with tool calls, so no state changes mid-request.
    @api.get("/events")
    async def events(after: Annotated[int, Query(ge=0)] = 0) -> c.EventsResponse:
        return c.EventsResponse(events=gate.audit.after(after))

    @api.get("/approvals")
    async def approvals() -> c.ApprovalsResponse:
        return c.ApprovalsResponse(approvals=list(reversed(gate.approvals.values())))

    @api.post("/approvals/{approval_id}")
    async def decide(approval_id: str, body: c.ApprovalDecision) -> c.Approval:
        try:
            return gate.resolve(approval_id, "approved" if body.decision == "approve" else "denied")
        except KeyError:
            raise HTTPException(404, "not_found") from None
        except ApprovalNotPending:
            raise HTTPException(409, "approval_not_pending") from None

    @api.get("/safeguards")
    async def safeguards() -> c.Safeguards:
        return gate.safeguards

    @api.post("/safeguards")
    async def switch(body: c.SafeguardsPatch) -> c.Safeguards:
        return gate.switch(body)

    @api.get("/sessions")
    async def sessions() -> c.SessionsResponse:
        return c.SessionsResponse(sessions=list(gate.sessions.values()))

    @api.get("/outbox")
    async def outbox() -> c.OutboxResponse:
        return c.OutboxResponse(items=gate.outbox)

    @api.get("/demo")
    async def demo() -> c.DemoState:
        state = gate.read_demo()
        if state is None:
            raise HTTPException(503, "demo_unavailable")
        return state

    @api.post("/reset")
    async def reset() -> c.OkResponse:
        gate.reset()
        return c.OkResponse(ok=True)

    app.include_router(api)
    return app
