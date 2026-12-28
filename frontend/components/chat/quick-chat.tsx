import { useEffect, useRef, useState } from "react";
import {
  MessagesSquare,
  Trash2,
  Maximize2,
  Minus,
  Sparkles,
  SquarePen,
} from "lucide-react";
import type { ChatState } from "./use-chat";
import type { Summary } from "@/lib/chat";
import { ConversationList } from "./history";
import { DeleteConversationDialog } from "./delete-conversation-dialog";
import { Thread } from "./thread";
import styles from "./quick-chat.module.css";

type Props = {
  state: ChatState;
  open: boolean;
  setOpen: (value: boolean) => void;
};

export function QuickChat({ state, open, setOpen }: Props) {
  const [showList, setShowList] = useState(false);
  const [deleting, setDeleting] = useState<Summary>();
  const launcher = useRef<HTMLButtonElement>(null);
  const panel = useRef<HTMLElement>(null);
  const { field, inbox, busy, reset, pending } = state;
  useEffect(() => {
    if (!open || showList) return;
    if (
      window.matchMedia("(pointer:fine)").matches &&
      field.current &&
      !field.current.disabled
    ) {
      field.current.focus({ preventScroll: true });
    } else panel.current?.focus({ preventScroll: true });
  }, [open, field, showList]);
  function minimize() {
    setOpen(false);
    requestAnimationFrame(() =>
      launcher.current?.focus({ preventScroll: true }),
    );
  }
  return (
    <>
      <button
        ref={launcher}
        inert={open}
        aria-expanded={open}
        data-visible={!open}
        type="button"
        title="Open AI Assistant"
        aria-label="Open AI Assistant"
        className={styles.launcher}
        onClick={() => setOpen(true)}
      >
        <Sparkles size={24} />
        {pending && (
          <span
            className="absolute right-0 top-0 size-3.5 rounded-full bg-amber-300 border-2 border-white motion-safe:animate-pulse"
            aria-label="Reply in progress"
          />
        )}
      </button>
      <section
        ref={panel}
        data-visible={open}
        inert={!open}
        aria-label="Quick chat"
        tabIndex={-1}
        className={styles.panel}
        onKeyDown={(event) => {
          if (deleting) return;
          if (event.key === "Escape" && !event.nativeEvent.isComposing) {
            event.preventDefault();
            if (showList) setShowList(false);
            else minimize();
          }
        }}
      >
        <div className={styles.content} inert={!!deleting}>
          <header className="flex shrink-0 items-center gap-1 bg-teal-800 text-white px-3 py-3">
            <span className="grid place-items-center size-9 bg-white/10 rounded-xl shrink-0">
              <Sparkles size={19} />
            </span>
            <div className="min-w-0 flex-1 ml-1.5">
              <h2 className="text-sm font-semibold truncate">AI Assistant</h2>
              <p className="text-xs text-teal-100 truncate">
                {inbox
                  ? inbox.provider === "demo"
                    ? "Local demo"
                    : "OpenAI · " + inbox.model
                  : "Connecting…"}
              </p>
            </div>
            <button
              disabled={busy}
              aria-label="New chat"
              title="New chat"
              onClick={() => {
                setShowList(false);
                reset();
              }}
            >
              <SquarePen size={17} />
            </button>
            <button
              aria-label="Expand AI Assistant"
              title="Expand AI Assistant"
              onClick={() => {
                location.hash = "chat";
              }}
            >
              <Maximize2 size={17} />
            </button>
            <button
              aria-label="Minimize AI Assistant"
              title="Minimize AI Assistant"
              onClick={minimize}
            >
              <Minus size={19} />
            </button>
          </header>
          {showList ? (
            <ConversationList
              state={state}
              close={() => setShowList(false)}
              onDelete={setDeleting}
              compact
            />
          ) : (
            <>
              <div className="flex shrink-0 items-center gap-2 border-b border-slate-100 px-3 py-1.5">
                <button
                  className="flex items-center shrink-0 gap-2 px-2 py-2 rounded-lg hover:bg-teal-50 text-sm font-semibold text-teal-800"
                  aria-label="Show conversations"
                  onClick={() => setShowList(true)}
                >
                  <MessagesSquare size={16} /> Conversations
                  {inbox && (
                    <span className="text-xs rounded-full bg-teal-50 px-2 py-0.5">
                      {inbox.conversations.length}
                    </span>
                  )}
                </button>
                {state.active && (
                  <>
                    <span
                      className="ml-auto text-xs text-slate-500 truncate"
                      title={state.active.title}
                    >
                      {state.active.title}
                    </span>
                    <button
                      className="p-2 rounded-lg text-slate-500 hover:bg-red-50 hover:text-red-700 disabled:opacity-50"
                      disabled={busy}
                      title="Delete conversation"
                      aria-label="Delete current conversation"
                      aria-haspopup="dialog"
                      onClick={() => setDeleting(state.active)}
                    >
                      <Trash2 size={16} />
                    </button>
                  </>
                )}
              </div>
              <Thread state={state} compact />
            </>
          )}
        </div>
        {deleting && (
          <DeleteConversationDialog
            item={deleting}
            remove={state.remove}
            close={() => setDeleting(undefined)}
          />
        )}
      </section>
    </>
  );
}
