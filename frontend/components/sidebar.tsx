import { useEffect, useRef, useState } from "react";
import {
  Sparkles,
  CalendarDays,
  BookOpen,
  CircleUserRound,
  Layers3,
  LogOut,
  Menu,
  PanelLeftClose,
  UsersRound,
  X,
} from "lucide-react";
import type { Identity } from "@/lib/auth";
import { cn } from "@/lib/utils";
import { Button } from "./ui/button";

import styles from "./sidebar.module.css";

export type Section = "home" | "leave" | "policies" | "chat";

export function Sidebar({
  user,
  section,
  logout,
}: {
  user: Identity;
  section: Section;
  logout: () => void;
}) {
  const drawer = useRef<HTMLDialogElement>(null);
  const [compact, setCompact] = useState(() => {
    if (typeof window === "undefined") return false;
    try {
      const preference = localStorage.getItem("hr-sidebar");
      if (preference) return preference === "compact";
    } catch {
      // Storage may be unavailable in private browsing.
    }
    return window.innerWidth < 1280;
  });
  const personal = user.role === "employee";
  const links = [
    {
      id: "home",
      href: personal ? "#profile" : "#employees",
      label: personal ? "My profile" : "Employees",
      icon: personal ? CircleUserRound : UsersRound,
    },
    { id: "leave", href: "#leave", label: "Leave", icon: CalendarDays },
    { id: "policies", href: "#policies", label: "Policies", icon: BookOpen },
    { id: "chat", href: "#chat", label: "AI Assistant", icon: Sparkles },
  ];
  const role = user.role === "hr" ? "HR" : personal ? "Employee" : "Admin";
  useEffect(() => {
    const desktop = window.matchMedia("(min-width: 64rem)");
    function closeOnDesktop() {
      if (desktop.matches) drawer.current?.close();
    }
    desktop.addEventListener("change", closeOnDesktop);
    return () => desktop.removeEventListener("change", closeOnDesktop);
  }, []);
  function toggle() {
    setCompact(!compact);
    try {
      localStorage.setItem("hr-sidebar", compact ? "expanded" : "compact");
    } catch {
      // Keep the in-memory preference for this session.
    }
  }
  const brand = (
    <div className="flex items-center gap-2.5 font-bold tracking-tight text-[17px] whitespace-nowrap">
      <span className="grid place-items-center size-9 rounded-xl bg-teal-800 text-white">
        <Layers3 size={21} />
      </span>
      AI HR Assistant
    </div>
  );
  function panel(small: boolean, mobile: boolean) {
    const toggleLabel = small ? "Expand sidebar" : "Collapse sidebar";
    return (
      <div className="flex h-full flex-col bg-white overflow-y-auto overflow-x-hidden">
        <div className="relative flex items-center shrink-0 h-20 px-[18px]">
          <div className={cn(styles.label, styles.brand)}>{brand}</div>
          <div className="absolute right-[18px]">
            {mobile ? (
              <Button
                variant="ghost"
                aria-label="Close navigation"
                onClick={() => drawer.current?.close()}
              >
                <X size={20} />
              </Button>
            ) : (
              <Button
                variant="ghost"
                aria-label={toggleLabel}
                title={toggleLabel}
                aria-expanded={!small}
                onClick={toggle}
              >
                <PanelLeftClose size={19} className={styles.toggle} />
              </Button>
            )}
          </div>
        </div>
        <nav
          aria-label="Workspace"
          className="shrink-0 px-3 py-5 border-t border-slate-100 space-y-1.5"
        >
          <p
            aria-hidden={small}
            className={cn(
              styles.label,
              "px-3 mb-3 text-[11px] font-semibold uppercase tracking-[0.13em] text-slate-500",
            )}
          >
            Workspace
          </p>
          {links.map(({ id, href, label, icon: Icon }) => (
            <a
              key={id}
              href={href}
              title={small ? label : undefined}
              aria-label={label}
              aria-current={section === id ? "page" : undefined}
              onClick={() => drawer.current?.close()}
              className={cn(
                "flex items-center rounded-lg h-11 gap-3 px-[14px] overflow-hidden text-sm font-semibold transition-colors",
                section === id
                  ? "bg-teal-800 text-white"
                  : "text-slate-600 hover:bg-slate-100 hover:text-teal-900",
              )}
            >
              <Icon size={19} className="shrink-0" />
              <span className={styles.label}>{label}</span>
            </a>
          ))}
        </nav>
        <div className="flex-1" />
        <div className="shrink-0 border-t border-slate-200 mx-3 py-4">
          <div
            className="flex items-center gap-2.5 mb-3 px-[6px] h-10"
            title={user.email + " · " + role}
          >
            <span className="grid place-items-center shrink-0 size-9 rounded-full text-teal-900 bg-teal-100 text-xs font-bold">
              {user.email.split("@")[0].slice(0, 2).toUpperCase()}
            </span>
            <div className={cn(styles.label, "shrink-0 w-40")}>
              <p className="truncate text-sm font-semibold">{user.email}</p>
              <p className="text-xs text-slate-500 mt-0.5">{role}</p>
            </div>
          </div>
          <Button
            variant="ghost"
            aria-label="Sign out"
            title="Sign out"
            onClick={() => {
              drawer.current?.close();
              logout();
            }}
            className="w-full h-10 text-slate-600 justify-start px-[15px] gap-3 overflow-hidden"
          >
            <LogOut size={17} className="shrink-0" />
            <span className={styles.label}>Sign out</span>
          </Button>
        </div>
      </div>
    );
  }
  return (
    <>
      <aside
        data-compact={compact}
        className={cn(
          styles.sidebar,
          "hidden lg:block sticky top-0 h-dvh shrink-0 border-r border-slate-200",
          compact ? "w-[72px]" : "w-64",
        )}
      >
        {panel(compact, false)}
      </aside>
      <header className="lg:hidden sticky top-0 z-10 flex items-center gap-3 border-b border-slate-200 bg-white px-4 h-16">
        <Button
          variant="ghost"
          aria-label="Open navigation"
          aria-haspopup="dialog"
          onClick={() => drawer.current?.showModal()}
        >
          <Menu size={22} />
        </Button>
        {brand}
      </header>
      <dialog
        ref={drawer}
        aria-label="Navigation"
        className={cn(
          styles.drawer,
          "m-0 h-dvh max-h-none w-72 max-w-[90vw] shadow-xl",
        )}
        onClick={(e) => {
          if (e.target === e.currentTarget) drawer.current?.close();
        }}
      >
        {panel(false, true)}
      </dialog>
    </>
  );
}
