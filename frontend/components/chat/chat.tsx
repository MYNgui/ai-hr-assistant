import { useState } from "react";
import { MessagesSquare, Plus, Minimize2 } from "lucide-react";
import { Thread } from "./thread";
import type { Summary } from "@/lib/chat";
import { DeleteConversationDialog } from "./delete-conversation-dialog";
import { ConversationList } from "./history";
import type { ChatState } from "./use-chat";
import { Button } from "../ui/button";

export function Chat({
  state,
  returnTo,
}: {
  state: ChatState;
  returnTo: () => void;
}) {
  const { inbox, active, busy, reset } = state;
  const [deleting, setDeleting] = useState<Summary>();
  const [showList, setShowList] = useState(false);
  const demo = inbox?.provider === "demo";
  return (
    <main className="chat-workspace isolate relative h-[calc(100dvh-4rem)] lg:h-dvh">
      <div
        inert={!!deleting}
        className="@container max-w-7xl mx-auto flex flex-col h-full p-4 sm:px-8 sm:py-7"
      >
        <div className="flex flex-wrap items-center justify-between gap-2 pb-4">
          <h1 className="text-xl sm:text-2xl font-bold tracking-tight">
            AI Assistant
          </h1>
          <div className="flex items-center gap-2">
            <Button
              variant="outline"
              title="Return to quick chat"
              aria-label="Return to quick chat"
              className="size-10 p-0"
              onClick={returnTo}
            >
              <Minimize2 size={17} />
            </Button>
            <Button
              className="px-3"
              disabled={busy}
              onClick={() => {
                setShowList(false);
                reset();
              }}
            >
              <Plus size={17} />
              New chat
            </Button>
          </div>
        </div>
        <div className="bg-white flex flex-1 min-h-0 border border-slate-200 shadow-xs rounded-2xl overflow-hidden">
          <div
            className={
              showList
                ? "flex w-full @min-[760px]:w-60 @min-[1024px]:w-68"
                : "hidden @min-[760px]:flex w-60 @min-[1024px]:w-68"
            }
          >
            <ConversationList
              onDelete={setDeleting}
              state={state}
              close={() => setShowList(false)}
            />
          </div>
          <section
            className={
              "min-w-0 flex-1 flex-col " +
              (showList ? "hidden @min-[760px]:flex" : "flex")
            }
          >
            <div className="flex px-3 sm:px-6 items-center gap-2 min-h-14 border-b border-slate-200">
              <Button
                variant="ghost"
                className="@min-[760px]:hidden shrink-0"
                title="Show conversations"
                aria-label="Show conversations"
                onClick={() => setShowList(true)}
              >
                <MessagesSquare size={18} />
              </Button>
              <span className="text-sm truncate text-slate-600">
                {active?.title ?? "New conversation"}
              </span>
              {inbox && (
                <span className="ml-auto text-xs font-semibold rounded-full px-3 py-1 bg-teal-50 text-teal-800 shrink-0">
                  {demo ? "Local demo" : "OpenAI · " + inbox.model}
                </span>
              )}
            </div>
            <Thread state={state} />
          </section>
        </div>
      </div>
      {deleting && (
        <DeleteConversationDialog
          item={deleting}
          remove={state.remove}
          close={() => setDeleting(undefined)}
        />
      )}
    </main>
  );
}
