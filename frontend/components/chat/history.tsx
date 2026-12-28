import { useEffect, useRef, useState } from "react";
import { X, MessageSquare, Trash2, Search } from "lucide-react";
import type { Summary } from "@/lib/chat";
import type { ChatState } from "./use-chat";
import { cn } from "@/lib/utils";
import { Button } from "../ui/button";

export function ConversationList({
  compact = false,
  state,
  onDelete,
  close,
}: {
  compact?: boolean;
  state: ChatState;
  onDelete: (item: Summary) => void;
  close: () => void;
}) {
  const { inbox, active, select, busy } = state;
  const [query, setQuery] = useState("");
  const list = useRef<HTMLDivElement>(null);
  const items = inbox?.conversations ?? [];
  const first = items[0]?.id;
  useEffect(() => {
    if (list.current) list.current.scrollTop = 0;
    setQuery("");
  }, [first, items[0]?.revision]);
  const filtered = items.filter((item) =>
    item.title.toLowerCase().includes(query.trim().toLowerCase()),
  );
  return (
    <section
      aria-label="Conversations"
      className="flex flex-1 flex-col w-full min-h-0 bg-slate-50/70 @min-[760px]:border-r border-slate-200"
    >
      <div className="min-h-14 px-4 flex items-center gap-2 border-b border-slate-200">
        <h2 className="text-sm font-semibold">Conversations</h2>
        {inbox && (
          <span className="text-xs font-medium text-slate-500">
            {items.length}
          </span>
        )}
        <Button
          variant="ghost"
          className="ml-auto @min-[760px]:hidden"
          aria-label="Close conversations"
          onClick={close}
        >
          <X size={18} />
        </Button>
      </div>
      {(items.length > 6 || query) && (
        <label className="flex items-center gap-2 mt-3 mx-3 px-3 py-2 bg-white rounded-lg border border-slate-200 text-slate-500 focus-within:border-teal-700">
          <Search size={15} />
          <input
            type="search"
            aria-label="Search conversations"
            className="min-w-0 flex-1 text-sm outline-none"
            placeholder="Search chats"
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
            }}
          />
        </label>
      )}
      <div
        ref={list}
        className="flex-1 min-h-0 overflow-y-auto overscroll-contain space-y-1 p-2.5"
      >
        {!filtered.length && (
          <p className="px-3 py-1 text-sm text-slate-500">
            {!inbox
              ? "Loading…"
              : query
                ? "No matching chats."
                : "Your chats will appear here."}
          </p>
        )}
        {filtered.map((item) => {
          const current = active?.id === item.id;
          return (
            <div
              key={item.id}
              className={cn(
                "group flex items-center rounded-lg pr-1",
                current
                  ? "bg-teal-100/70 text-teal-900"
                  : "text-slate-600 hover:bg-slate-100",
              )}
            >
              <button
                disabled={busy}
                aria-current={current ? "true" : undefined}
                title={
                  item.title +
                  " · " +
                  new Date(item.updated_at).toLocaleString()
                }
                aria-label={item.title}
                className="flex min-w-0 flex-1 items-center gap-2.5 pl-3 py-2.5 text-left disabled:cursor-wait focus-visible:outline-offset-[-2px]"
                onClick={() => {
                  select(item);
                  close();
                }}
              >
                <MessageSquare size={15} className="shrink-0" />
                <span
                  className={cn("text-sm truncate", current && "font-semibold")}
                >
                  {item.title}
                </span>
              </button>
              <Button
                variant="ghost"
                className={cn(
                  "size-8 shrink-0 hover:bg-red-50 hover:text-red-700",
                  !compact &&
                    "pointer-fine:opacity-0 group-hover:opacity-100 group-focus-within:opacity-100",
                )}
                aria-label={"Delete " + item.title}
                disabled={busy}
                title="Delete conversation"
                aria-haspopup="dialog"
                onClick={() => onDelete(item)}
              >
                <Trash2 size={15} />
              </Button>
            </div>
          );
        })}
      </div>
    </section>
  );
}
