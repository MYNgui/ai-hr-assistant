import { useEffect, useRef } from "react";
import {
  Sparkles,
  ArrowUp,
  CalendarDays,
  Mail,
  BookOpen,
  CalendarPlus,
} from "lucide-react";
import { LeaveCard } from "./leave-card";
import type { ChatState } from "./use-chat";
import { Button } from "../ui/button";
import { cn } from "@/lib/utils";

const examples = [
  { icon: CalendarDays, text: "How do I check my leave balance?" },
  { icon: Mail, text: "Draft a leave request email." },
  { icon: BookOpen, text: "What is the annual leave policy?" },
];

export function Thread({
  state,
  compact = false,
}: {
  state: ChatState;
  compact?: boolean;
}) {
  const { inbox, turns, draft, setDraft, pending, error, field, busy, send } =
    state;
  const suggestions = inbox?.self_service
    ? [
        { icon: CalendarDays, text: "What is my leave balance?" },
        { icon: CalendarPlus, text: "Help me apply for leave." },
        examples[2],
      ]
    : examples;
  const demo = inbox?.provider === "demo";
  const scroll = useRef<HTMLDivElement>(null);
  const follow = useRef(true);
  const threadId = state.active?.id;
  useEffect(() => {
    follow.current = true;
  }, [threadId]);
  useEffect(() => {
    if (pending?.question) follow.current = true;
  }, [pending?.question]);
  useEffect(() => {
    const el = scroll.current;
    if (el && follow.current) el.scrollTop = el.scrollHeight;
  }, [pending, turns, error]);
  return (
    <>
      <div
        ref={scroll}
        onScroll={(event) => {
          const el = event.currentTarget;
          follow.current =
            el.scrollHeight - el.clientHeight - el.scrollTop < 24;
        }}
        className={
          compact
            ? "flex-1 min-h-0 overflow-y-auto overscroll-contain px-4 py-4"
            : "flex-1 min-h-0 overflow-y-auto px-4 sm:px-8 py-5"
        }
      >
        {!inbox && !error && <p>Connecting…</p>}
        {inbox && !turns.length && !pending && (
          <div className="flex min-h-full flex-col items-center justify-center text-center">
            {!compact && (
              <div className="rounded-2xl p-4 bg-teal-50 text-teal-800">
                <Sparkles size={30} />
              </div>
            )}
            <h2
              className={
                compact
                  ? "text-xl font-semibold tracking-tight"
                  : "mt-5 text-2xl font-semibold tracking-tight"
              }
            >
              How can I help?
            </h2>
            <p className="text-slate-500 text-sm mt-2 max-w-md">
              {inbox.self_service
                ? "Check your profile, leave balance or eligibility. You decide whether to submit."
                : demo
                  ? compact
                    ? "Search policies or try a preset reply."
                    : "Search published policies in English or Chinese, or try a preset reply."
                  : "Ask about published policies or get help drafting a message."}
            </p>
            <div
              className={
                compact
                  ? "grid gap-2 mt-5 w-full"
                  : "grid sm:grid-cols-3 gap-3 mt-7 w-full max-w-2xl"
              }
            >
              {suggestions.map(({ icon: Icon, text }) => (
                <button
                  key={text}
                  disabled={busy}
                  onClick={() => send(text)}
                  className={cn(
                    "flex items-center gap-3 border border-slate-200 hover:border-teal-600 hover:bg-teal-50/50 rounded-xl text-left text-sm font-medium",
                    compact ? "p-3" : "sm:flex-col sm:items-start p-4",
                  )}
                >
                  <Icon size={19} className="text-teal-700 shrink-0" />
                  {text}
                </button>
              ))}
            </div>
          </div>
        )}
        <div
          role="log"
          aria-label="Conversation"
          className="space-y-6 max-w-3xl mx-auto"
        >
          {(pending ? [...turns, pending] : turns).map(
            ({ question, answer, sources, tool }, i) => (
              <div
                key={i}
                className="space-y-5 whitespace-pre-wrap [overflow-wrap:anywhere] text-[15px] leading-6"
              >
                <div className="ml-auto w-fit max-w-[85%] px-4 py-2.5 rounded-2xl rounded-br-sm bg-teal-800 text-white">
                  {question}
                </div>
                <div className="flex gap-3">
                  <span className="p-2 h-fit rounded-xl bg-teal-50 text-teal-800">
                    <Sparkles size={18} />
                  </span>
                  <div className="min-w-0 pt-1">
                    {answer || "…"}
                    {tool?.draft && (
                      <LeaveCard
                        key={tool.token ?? tool.state}
                        tool={tool}
                        latest={i === turns.length - 1 && !pending}
                        state={state}
                      />
                    )}
                    {!!sources?.length && (
                      <div className="mt-3 text-sm space-y-2">
                        <p className="text-xs font-semibold text-slate-500">
                          Sources
                        </p>
                        {sources.map((source, index) => (
                          <details
                            key={index}
                            className="rounded-lg border border-teal-100 bg-teal-50/50 px-3 py-2"
                          >
                            <summary className="cursor-pointer text-teal-800 font-medium">
                              [{index + 1}] {source.filename} ·{" "}
                              {source.page
                                ? "Page " + source.page
                                : "Passage " + source.number}
                            </summary>
                            <blockquote className="pt-2 text-slate-700">
                              {source.text}
                            </blockquote>
                          </details>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              </div>
            ),
          )}
        </div>
      </div>
      <div className={cn("px-3 pb-4 pt-2", !compact && "sm:px-6")}>
        {error && (
          <p role="alert" className="text-sm text-red-700 mb-3">
            {error}{" "}
            {!inbox && (
              <button className="underline" onClick={() => location.reload()}>
                Retry
              </button>
            )}
          </p>
        )}
        <form
          className="flex items-end gap-2 rounded-xl border border-slate-300 focus-within:border-teal-700 p-2"
          onSubmit={(e) => {
            e.preventDefault();
            send(draft);
          }}
        >
          <textarea
            ref={field}
            aria-label="Message"
            placeholder="Ask about HR…"
            maxLength={2000}
            rows={compact ? 1 : 2}
            className="flex-1 min-w-0 resize-none p-2 outline-none text-sm"
            value={draft}
            disabled={!inbox || busy}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={(e) => {
              if (
                e.key === "Enter" &&
                !e.shiftKey &&
                !e.nativeEvent.isComposing
              ) {
                e.preventDefault();
                send(draft);
              }
            }}
          />
          <Button
            className="size-10 p-0"
            aria-label="Send"
            disabled={!inbox || busy || !draft.trim()}
          >
            <ArrowUp size={20} />
          </Button>
        </form>
        <p className="mt-2 text-center text-xs text-slate-500">
          {demo
            ? "Local demo. "
            : inbox
              ? "Messages and matching excerpts go to OpenAI. "
              : ""}
          {inbox?.self_service
            ? "Leave requests require your confirmation."
            : "Self-service requires an Employee account."}
        </p>
      </div>
    </>
  );
}
