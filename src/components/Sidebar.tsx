"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { setToken } from "@/lib/api";
import { useAdmin } from "./ui";
import { Icon, type IconName } from "./Icon";
import { Logo } from "./Logo";

const NAV: [string, string, IconName][] = [
  ["/", "Beranda", "dashboard"],
  ["/chat", "Chat", "chat"],
  ["/library", "Dokumen", "library"],
  ["/capture", "Tambah dokumen", "upload"],
  ["/logs", "Log", "list"],
  ["/settings", "Pengaturan", "settings"],
];

export function Sidebar() {
  const path = usePathname();
  const admin = useAdmin();
  const [open, setOpen] = useState(false);
  return (
    <>
      <div className="fixed left-3 top-3 z-30 md:hidden">
        <button className="btn btn-sm" onClick={() => setOpen(!open)} aria-label="Menu"><Icon name="menu" /></button>
      </div>
      <aside className={`fixed inset-y-0 left-0 z-20 flex w-64 flex-col border-r border-line bg-surface px-4 py-5 transition-transform md:translate-x-0 ${open ? "translate-x-0" : "-translate-x-full"}`}>
        <div className="mb-6 flex items-center gap-2.5 px-2">
          <Logo size={34} />
          <div className="font-semibold">KB Assistant</div>
        </div>
        <nav className="flex flex-col gap-1">
          {NAV.map(([href, label, icon]) => {
            const active = href === "/" ? path === "/" : path.startsWith(href);
            return (
              <Link key={href} href={href} onClick={() => setOpen(false)}
                className={`flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm transition-colors ${active ? "bg-blue-100 font-medium text-blue-600" : "text-muted hover:bg-blue-50 hover:text-ink"}`}>
                <Icon name={icon} size={18} />
                {label}
              </Link>
            );
          })}
        </nav>
        {admin && (
          <button className="mt-auto flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm text-muted hover:bg-blue-50 hover:text-ink" onClick={() => setToken(null)}>
            <Icon name="lock" size={18} /> Keluar admin
          </button>
        )}
      </aside>
    </>
  );
}
