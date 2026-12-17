import { loadLaboratoryStatus } from "@/lib/api";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function GET() {
  const status = await loadLaboratoryStatus();

  return Response.json(status, {
    headers: {
      "Cache-Control": "no-store, max-age=0",
    },
  });
}
