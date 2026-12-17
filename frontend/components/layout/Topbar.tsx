"use client";

import { Menu } from "lucide-react";
import { usePathname } from "next/navigation";

import { navigation } from "@/components/layout/navigation";
import { cx } from "@/lib/cx";
import {
  apiTone,
  databaseTone,
  environmentTone,
  formatApi,
  formatDatabase,
  formatEnvironment,
  toneClass,
  type StatusTone,
} from "@/lib/status";
import type { LaboratoryStatus } from "@/lib/types";

function Readout({
  label,
  value,
  tone,
}: {
  label: string;
  value: string;
  tone: StatusTone;
}) {
  const colors = toneClass(tone);

  return (
    <div className="flex items-center gap-2">
      <span className={cx("size-1.5 shrink-0", colors.marker)} aria-hidden="true" />
      <span className="font-mono text-[10px] uppercase tracking-[0.14em] text-quiet">
        {label}
      </span>
      <span className={cx("font-mono text-xs tracking-wide", colors.text)}>{value}</span>
    </div>
  );
}

export function Topbar({
  status,
  menuOpen,
  onMenu,
}: {
  status: LaboratoryStatus;
  menuOpen: boolean;
  onMenu: () => void;
}) {
  const pathname = usePathname();
  const current = navigation.find((item) =>
    item.href === "/" ? pathname === "/" : pathname.startsWith(item.href),
  );

  return (
    <header className="sticky top-0 z-20 flex flex-col gap-3 border-b border-line bg-background px-4 py-3 md:flex-row md:items-center md:justify-between md:px-6">
      <div className="flex items-center gap-2">
        <button
          type="button"
          className="inline-flex size-11 items-center justify-center text-foreground lg:hidden"
          aria-label="Open navigation"
          aria-expanded={menuOpen}
          aria-controls="observatory-navigation"
          onClick={onMenu}
        >
          <Menu size={18} strokeWidth={1.5} aria-hidden="true" />
        </button>
        <p className="text-sm font-medium tracking-wide text-foreground">
          {current?.label ?? "Observatory"}
        </p>
      </div>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2 md:justify-end">
        <Readout label="Backend" value={formatApi(status.api)} tone={apiTone(status.api)} />
        <Readout
          label="Database"
          value={formatDatabase(status.database)}
          tone={databaseTone(status.database)}
        />
        <Readout
          label="Environment"
          value={formatEnvironment(status.environment)}
          tone={environmentTone(status.environment)}
        />
      </div>
    </header>
  );
}
