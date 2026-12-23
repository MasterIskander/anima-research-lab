import {
  authorizePrivilegedWrite,
  classifyWriteRoute,
} from "@/lib/agent-proxy";
import { proxyResponseHeaders } from "@/lib/stream-proxy";

const API_ORIGIN = process.env.ANIMA_INTERNAL_API_URL ?? "http://backend:8000";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";

type RouteContext = {
  params: Promise<{ path: string[] }>;
};

export async function GET(request: Request, context: RouteContext) {
  const { path } = await context.params;
  const url = new URL(request.url);
  const headers = new Headers();
  const accept = request.headers.get("accept");
  const lastEventId = request.headers.get("last-event-id");
  if (accept) {
    headers.set("Accept", accept);
  }
  if (lastEventId) {
    headers.set("Last-Event-ID", lastEventId);
  }
  const upstream = await fetch(`${API_ORIGIN}/api/v1/${path.join("/")}${url.search}`, {
    headers,
    cache: "no-store",
    signal: request.signal,
  });
  return new Response(upstream.body, {
    status: upstream.status,
    headers: proxyResponseHeaders(upstream.headers.get("Content-Type")),
  });
}

async function proxyWrite(request: Request, context: RouteContext) {
  const { path } = await context.params;
  const url = new URL(request.url);
  const kind = classifyWriteRoute(request.method, path);
  if (kind === "rejected") {
    return Response.json({ detail: "This write route is not allowed" }, { status: 403 });
  }
  const headers = new Headers();
  const contentType = request.headers.get("content-type");
  if (contentType) {
    headers.set("Content-Type", contentType);
  }
  if (kind === "privileged") {
    const decision = authorizePrivilegedWrite({
      originHeader: request.headers.get("origin"),
      hostHeader: request.headers.get("host"),
      publicOrigin: process.env.ANIMA_PUBLIC_ORIGIN,
    });
    if (!decision.ok) {
      return Response.json({ detail: decision.detail }, { status: decision.status });
    }
    const operatorToken = process.env.ANIMA_OPERATOR_TOKEN;
    if (!operatorToken) {
      return Response.json(
        { detail: "Agent management is not configured" },
        { status: 503 },
      );
    }
    headers.set("X-Anima-Operator-Token", operatorToken);
  }
  const upstream = await fetch(`${API_ORIGIN}/api/v1/${path.join("/")}${url.search}`, {
    method: request.method,
    headers,
    body: await request.text(),
    cache: "no-store",
    signal: request.signal,
  });
  return new Response(upstream.body, {
    status: upstream.status,
    headers: proxyResponseHeaders(upstream.headers.get("Content-Type")),
  });
}

export async function POST(request: Request, context: RouteContext) {
  return proxyWrite(request, context);
}

export async function PATCH(request: Request, context: RouteContext) {
  return proxyWrite(request, context);
}
