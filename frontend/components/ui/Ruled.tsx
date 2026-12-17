import type { ReactNode } from "react";

import { cx } from "@/lib/cx";

export function Ruled({
  stripeClassName,
  columnsClassName,
  children,
}: {
  stripeClassName?: string;
  columnsClassName?: string;
  children: ReactNode;
}) {
  return (
    <div className="border border-line bg-line">
      {stripeClassName ? <div className={cx("h-px", stripeClassName)} /> : null}
      <div className={cx("grid gap-px", columnsClassName)}>{children}</div>
    </div>
  );
}

export function RuledCell({
  children,
  className,
}: {
  children: ReactNode;
  className?: string;
}) {
  return <div className={cx("min-w-0 bg-surface px-4 py-4 md:px-5", className)}>{children}</div>;
}
