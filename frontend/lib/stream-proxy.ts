export function proxyResponseHeaders(contentType: string | null): Headers {
  const headers = new Headers();
  if (contentType) {
    headers.set("Content-Type", contentType);
  }
  headers.set("Cache-Control", "no-cache");
  headers.set("X-Accel-Buffering", "no");
  return headers;
}

export function isEventStream(contentType: string | null): boolean {
  return typeof contentType === "string" && contentType.startsWith("text/event-stream");
}
