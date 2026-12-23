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
