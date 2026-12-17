"use client";

import { X } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { Mark } from "@/components/brand/Mark";
import { navigation } from "@/components/layout/navigation";
import { cx } from "@/lib/cx";

export function Sidebar({
  open,
  onNavigate,
}: {
  open: boolean;
  onNavigate: () => void;
}) {
  const pathname = usePathname();

  return (
    <aside
      id="observatory-navigation"
      className={cx(
        "flex w-64 flex-col border-r border-line bg-shell lg:sticky lg:top-0 lg:h-dvh",
        open
          ? "max-lg:fixed max-lg:inset-y-0 max-lg:left-0 max-lg:z-40"
          : "max-lg:hidden",
      )}
    >
      <div className="flex items-center justify-between gap-3 border-b border-line px-5 py-5">
        <Link href="/" onClick={onNavigate} className="flex items-center gap-3">
          <Mark className="size-8 text-accent" />
          <span>
            <span className="block text-sm font-medium tracking-[0.18em] text-foreground">
              ANIMA
            </span>
            <span className="mt-0.5 block font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">
              Observatory
            </span>
          </span>
        </Link>
        <button
          type="button"
          className="inline-flex size-11 items-center justify-center text-muted lg:hidden"
          onClick={onNavigate}
          aria-label="Close navigation"
        >
          <X size={18} strokeWidth={1.5} aria-hidden="true" />
        </button>
      </div>

      <nav aria-label="Observatory sections" className="flex-1 overflow-y-auto px-3 py-4">
        <p className="px-3 pb-2 font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">
          Sections
        </p>
        <ul className="flex flex-col gap-1">
          {navigation.map((item) => {
            const active =
              item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
            const Icon = item.icon;

            return (
              <li key={item.href}>
                <Link
                  href={item.href}
                  aria-current={active ? "page" : undefined}
                  onClick={onNavigate}
                  className={cx(
                    "flex min-h-11 items-center gap-3 border-l-2 px-3 text-sm",
                    active
                      ? "border-accent bg-raised text-foreground"
                      : "border-transparent text-muted hover:bg-raised hover:text-foreground",
                  )}
                >
                  <Icon size={16} strokeWidth={1.5} aria-hidden="true" />
                  {item.label}
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>

      <footer className="border-t border-line px-5 py-4">
        <p className="text-sm font-medium tracking-[0.14em] text-foreground">ANIMA</p>
        <p className="mt-1 text-xs text-muted">Open Research Laboratory</p>
        <p className="mt-2 font-mono text-[11px] text-quiet">Version 0.1</p>
      </footer>
    </aside>
  );
}
