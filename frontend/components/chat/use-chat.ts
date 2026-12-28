import { useEffect, useRef, useState } from "react";
import {
  chat,
  streamReply,
  type Decision,
  type Summary,
  type Inbox,
  type Turn,
  type Tool,
} from "@/lib/chat";

export type ChatState = ReturnType<typeof useChat>;

export function useChat(visible: boolean) {
  const [inbox, setInbox] = useState<Inbox>();
  const [active, setActive] = useState<Summary>();
  const [turns, setTurns] = useState<Turn[]>([]);
  const [draft, setDraft] = useState("");
  const [leaveEdit, setLeaveEdit] = useState<{
    token: string;
    fields: NonNullable<Tool["draft"]>;
  }>();
  const [loading, setLoading] = useState(false);

  const [pending, setPending] = useState<Turn>();
  const [error, setError] = useState("");
  const drafts = useRef(new Map<string, string>());
  const field = useRef<HTMLTextAreaElement>(null);
  const controller = useRef<AbortController | null>(null);
  const busy = loading || !!pending;

  useEffect(() => {
    if (!visible || busy) return;
    let mounted = true;
    chat
      .list()
      .then((result) => {
        if (!mounted) return;
        setInbox(result);
        if (active && !result.conversations.some((c) => c.id === active.id))
          reset();
      })
      .catch((e) => {
        if (mounted) setError(e.message);
      });
    return () => {
      mounted = false;
    };
  }, [visible, busy]);
  useEffect(() => () => controller.current?.abort(), []);
  function rememberDraft() {
    const key = active?.id ?? "new";
    if (draft) drafts.current.set(key, draft);
    else drafts.current.delete(key);
  }
  function reset() {
    setLeaveEdit(undefined);
    if (active) rememberDraft();
    setActive(undefined);
    setTurns([]);
    setDraft(active ? (drafts.current.get("new") ?? "") : "");
    setError("");
    field.current?.focus();
  }
  async function select(item: Summary) {
    rememberDraft();
    setLoading(true);
    setError("");
    try {
      const messages = await chat.read(item.id);
      setLeaveEdit(undefined);
      setTurns(messages);
      setActive({ ...item, revision: messages.length });
      setDraft(drafts.current.get(item.id) ?? "");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }
  async function remove(id: string) {
    setLoading(true);
    try {
      await chat.remove(id);
      if (active?.id === id) reset();
      drafts.current.delete(id);
      setInbox(
        (prev) =>
          prev && {
            ...prev,
            conversations: prev.conversations.filter((c) => c.id !== id),
          },
      );
    } finally {
      setLoading(false);
    }
  }
  async function decide(data: Decision) {
    if (!active || busy) return;
    setLoading(true);
    setError("");
    try {
      const tool = await chat.decide(active.id, data);
      setLeaveEdit(undefined);
      setTurns((previous) =>
        previous.map((turn) =>
          turn.tool?.token === data.token ? { ...turn, tool } : turn,
        ),
      );
      if (tool.state === "submitted")
        window.dispatchEvent(new Event("leave-submitted"));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }
  async function send(text: string) {
    const question = text.trim();
    if (!question || busy || !inbox || controller.current) return;
    const req = new AbortController();
    controller.current = req;
    setError("");
    setPending({ question, answer: "" });
    setDraft("");
    let answer = "";
    try {
      const {
        done: summary,
        sources,
        tool,
      } = await streamReply(
        question,
        inbox.provider,
        active,
        req.signal,
        (partial) => {
          answer = partial;
          setPending({ question, answer });
        },
      );
      drafts.current.delete(active?.id ?? "new");
      setInbox(
        (prev) =>
          prev && {
            ...prev,
            conversations: [
              summary,
              ...prev.conversations.filter((c) => c.id !== summary.id),
            ],
          },
      );
      setLeaveEdit(undefined);
      setActive(summary);
      setTurns((previous) => [
        ...previous,
        { question, answer, sources, tool },
      ]);
    } catch (e) {
      if (!req.signal.aborted) {
        setError((e as Error).message);
        setDraft(question);
      }
    } finally {
      controller.current = null;
      setPending(undefined);
      requestAnimationFrame(() => {
        if (document.activeElement === document.body)
          field.current?.focus({ preventScroll: true });
      });
    }
  }
  return {
    inbox,
    active,
    turns,
    draft,
    setDraft,
    pending,
    error,
    field,
    busy,
    reset,
    select,
    remove,
    send,
    decide,
    leaveEdit,
    setLeaveEdit,
  };
}
