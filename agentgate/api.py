"""The panel's HTTP API and the door to /mcp. Formats: contracts/README.md, section 3."""

import hmac
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Query
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.datastructures import Headers
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.routing import Route
from starlette.types import ASGIApp, Receive, Scope, Send

from agentgate import contract as c
from agentgate.gate import ApprovalNotPending, Gate
from agentgate.proxy import Proxy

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


class Doorman:
    """Knows who a bearer token belongs to: the panel or one of the agents."""

    def __init__(self, panel_token: str, agent_tokens: dict[str, c.AgentId]) -> None:
        self.owners = {panel_token: "panel", **agent_tokens}

    def who(self, authorization: str) -> str:
        scheme, _, token = authorization.partition(" ")
        found = [who for known, who in self.owners.items() if hmac.compare_digest(token.encode(), known.encode())]
        if scheme.lower() != "bearer" or not found:
            raise HTTPException(401, "unauthorized")
        return found[0]


class McpDoor:
    """Lets agents through to the MCP server and tells it which agent is calling."""

    def __init__(self, doorman: Doorman, mcp_app: ASGIApp) -> None:
        self.doorman = doorman
        self.mcp_app = mcp_app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        agent_id = self.doorman.who(Headers(scope=scope).get("authorization", ""))
        if agent_id == "panel":
            raise HTTPException(403, "forbidden")
        await self.mcp_app({**scope, "agent_id": agent_id}, receive, send)


def create_app(gate: Gate, proxy: Proxy, panel_token: str, agent_tokens: dict[str, c.AgentId]) -> FastAPI:
    doorman = Doorman(panel_token, agent_tokens)

    def panel_only(authorization: Annotated[str, Header()] = "") -> None:
        if doorman.who(authorization) != "panel":
            raise HTTPException(403, "forbidden")

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        async with proxy.run():
            yield

    app = FastAPI(title="AgentGate", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    api = APIRouter(prefix="/api", dependencies=[Depends(panel_only)])

    @app.exception_handler(StarletteHTTPException)
    async def http_error(_, exc: StarletteHTTPException) -> JSONResponse:
        return error(exc.status_code, "not_found" if exc.detail == "Not Found" else str(exc.detail))

    @app.exception_handler(RequestValidationError)
    async def invalid(_, __) -> JSONResponse:
        return error(422, "invalid_request")

    # Every handler is async: they share the event loop with tool calls, so no state changes mid-request.
    @api.get("/events")
    async def events(after: Annotated[int | None, Query(ge=0)] = None) -> c.EventsResponse:
        return c.EventsResponse(events=gate.audit.latest() if after is None else gate.audit.after(after))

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
    app.router.routes.append(Route("/mcp", McpDoor(doorman, proxy.http_app)))
    return app
