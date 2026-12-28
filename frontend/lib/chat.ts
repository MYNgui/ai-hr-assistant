import type { Kind } from "./leave";
import { request } from "./api";
export type Summary = {
  id: string;
  title: string;
  revision: number;
  updated_at: string;
};
export type Inbox = {
  self_service: boolean;
  provider: "demo" | "openai";
  model: string;
  conversations: Summary[];
};
export type Source = {
  filename: string;
  number: number;
  page: number | null;
  text: string;
};
export type Tool = {
  name:
    | "get_my_profile"
    | "get_leave_balance"
    | "check_leave_eligibility"
    | "prepare_leave";
  state: "info" | "draft" | "ready" | "cancelled" | "submitted";
  draft: {
    leave_type: Kind | null;
    start_date: string | null;
    end_date: string | null;
    reason: string | null;
  } | null;
  token: string | null;
  expires_at: string | null;
  days: number | null;
  available: number | null;
  request_id: number | null;
};
export type Decision = {
  token: string;
  action: "confirm" | "cancel" | "review";
  application?: Record<string, FormDataEntryValue>;
};
export type Turn = {
  question: string;
  answer: string;
  sources?: Source[];
  tool?: Tool | null;
};
const root = "/api/chat/conversations";
export const chat = {
  decide: (id: string, data: Decision): Promise<Tool> =>
    request(root + "/" + id + "/leave", "POST", data),
  list: (): Promise<Inbox> => request(root),
  read: (id: string): Promise<Turn[]> => request(root + "/" + id),
  remove: (id: string): Promise<void> => request(root + "/" + id, "DELETE"),
};

export async function streamReply(
  message: string,
  provider: Inbox["provider"],
  current: Summary | undefined,
  signal: AbortSignal,
  onText: (text: string) => void,
): Promise<{ done: Summary; sources: Source[]; tool: Tool | null }> {
  const res = await fetch("/api/chat/stream", {
    method: "POST",
    signal,
    cache: "no-store",
    headers: { "Content-Type": "application/json", "X-HR-Request": "1" },
    body: JSON.stringify({
      message,
      provider,
      conversation_id: current?.id,
      revision: current?.revision ?? 0,
    }),
  });
  if (res.status === 401) window.dispatchEvent(new Event("session-ended"));
  if (!res.ok || !res.body) {
    const { detail } = await res.json().catch(() => ({}));
    throw new Error(
      typeof detail === "string"
        ? detail
        : "Unable to send. Check your message and try again.",
    );
  }
  const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
  let pending = "";
  let answer = "";
  // A network chunk may contain multiple records or part of a UTF-8 character.
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    const lines = (pending + value).split("\n");
    pending = lines.pop() ?? "";
    for (const line of lines) {
      if (!line) continue;
      const item = JSON.parse(line);
      if (item.error) throw new Error(item.error);
      if (item.done) return item;
      if (typeof item.delta === "string") {
        answer += item.delta;
        onText(answer);
      }
    }
  }
  throw new Error("Connection interrupted. Check history before resending.");
}
