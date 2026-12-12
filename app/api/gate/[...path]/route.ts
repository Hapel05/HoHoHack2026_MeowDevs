import type { NextRequest } from "next/server";

import { getAgentGatePanelToken, getAgentGateUrl, isConnectionRefusedError } from "@/lib/agentgate-config";

type GateRouteContext = {
  params: Promise<{ path: string[] }>;
};

function buildUpstreamUrl(segments: string[], search: string): string | null {
  if (segments.length === 0) return null;
  for (const segment of segments) {
    if (!segment || segment === "." || segment === "..") return null;
  }
  const encodedPath = segments.map((segment) => encodeURIComponent(segment)).join("/");
  return `${getAgentGateUrl()}/api/${encodedPath}${search}`;
}

function isSameOriginPost(request: NextRequest): boolean {
  const fetchSite = request.headers.get("sec-fetch-site");
  if (fetchSite && fetchSite !== "same-origin") {
    return false;
  }

  const origin = request.headers.get("origin");
  if (!origin) {
    return false;
  }

  const expectedHost = request.headers.get("host") ?? request.nextUrl.host;
  try {
    const parsed = new URL(origin);
    return (parsed.protocol === "http:" || parsed.protocol === "https:") && parsed.host === expectedHost;
  } catch {
    return false;
  }
}

async function proxyToAgentGate(request: NextRequest, context: GateRouteContext, method: "GET" | "POST") {
  if (method === "POST" && !isSameOriginPost(request)) {
    return Response.json(
      { error: { code: "forbidden", message: "Żądanie POST do panelu wymaga nagłówka Origin z tego samego adresu." } },
      { status: 403 },
    );
  }

  const { path } = await context.params;
  const upstreamUrl = buildUpstreamUrl(path, request.nextUrl.search);

  if (!upstreamUrl) {
    return Response.json(
      { error: { code: "invalid_request", message: "Nieprawidłowa ścieżka API AgentGate." } },
      { status: 400 },
    );
  }

  const headers = new Headers();
  const panelToken = getAgentGatePanelToken();
  if (panelToken) {
    headers.set("Authorization", `Bearer ${panelToken}`);
  }

  const accept = request.headers.get("accept");
  if (accept) headers.set("Accept", accept);

  const init: RequestInit = {
    method,
    headers,
    cache: "no-store",
  };

  if (method === "POST") {
    const contentType = request.headers.get("content-type");
    if (contentType) headers.set("Content-Type", contentType);
    const body = await request.arrayBuffer();
    if (body.byteLength > 0) {
      init.body = body;
    }
  }

  try {
    const upstream = await fetch(upstreamUrl, init);
    const responseBody = await upstream.arrayBuffer();
    const responseHeaders = new Headers();
    responseHeaders.set("Cache-Control", "no-store");

    const upstreamContentType = upstream.headers.get("content-type");
    if (upstreamContentType) {
      responseHeaders.set("Content-Type", upstreamContentType);
    }

    return new Response(responseBody, {
      status: upstream.status,
      headers: responseHeaders,
    });
  } catch (error) {
    if (isConnectionRefusedError(error) || error instanceof TypeError) {
      return Response.json({ error: "AgentGate backend offline" }, { status: 503 });
    }
    console.error("AgentGate proxy error:", error);
    return Response.json({ error: "AgentGate backend offline" }, { status: 503 });
  }
}

export async function GET(request: NextRequest, context: GateRouteContext) {
  return proxyToAgentGate(request, context, "GET");
}

export async function POST(request: NextRequest, context: GateRouteContext) {
  return proxyToAgentGate(request, context, "POST");
}
