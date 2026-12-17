import { SectionHeading } from "@/components/dashboard/SectionHeading";
import { Ruled, RuledCell } from "@/components/ui/Ruled";
import { cx } from "@/lib/cx";
import {
  apiDetail,
  apiTone,
  databaseDetail,
  databaseTone,
  environmentDetail,
  environmentTone,
  formatApi,
  formatDatabase,
  formatEnvironment,
  toneClass,
  type StatusTone,
} from "@/lib/status";
import type { LaboratoryStatus } from "@/lib/types";

function Reading({
  label,
  value,
  detail,
  tone,
}: {
  label: string;
  value: string;
  detail: string;
  tone: StatusTone;
}) {
  const colors = toneClass(tone);

  return (
    <RuledCell>
      <div className="flex items-center gap-2">
        <span className={cx("size-1.5", colors.marker)} aria-hidden="true" />
        <p className="font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">{label}</p>
      </div>
      <p className={cx("mt-3 font-mono text-base tracking-wide", colors.text)}>{value}</p>
      <p className="mt-2 text-sm leading-6 text-muted">{detail}</p>
    </RuledCell>
  );
}

export function StatusOverview({ status }: { status: LaboratoryStatus }) {
  return (
    <section aria-labelledby="laboratory-status">
      <SectionHeading id="laboratory-status" title="Laboratory status" />
      <Ruled columnsClassName="md:grid-cols-3">
        <Reading
          label="Backend API"
          value={formatApi(status.api)}
          detail={apiDetail(status)}
          tone={apiTone(status.api)}
        />
        <Reading
          label="Database"
          value={formatDatabase(status.database)}
          detail={databaseDetail(status)}
          tone={databaseTone(status.database)}
        />
        <Reading
          label="Environment"
          value={formatEnvironment(status.environment)}
          detail={environmentDetail(status)}
          tone={environmentTone(status.environment)}
        />
      </Ruled>
    </section>
  );
}
