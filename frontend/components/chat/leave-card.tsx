import { CalendarDays } from "lucide-react";
import { labels } from "@/lib/leave";
import type { Tool } from "@/lib/chat";
import type { ChatState } from "./use-chat";
import { Button } from "../ui/button";

const input =
  "block mt-1 w-full min-w-0 rounded-lg bg-white p-2 border border-slate-200 text-sm text-slate-900";

export function LeaveCard({
  tool,
  latest,
  state,
}: {
  tool: Tool;
  latest: boolean;
  state: ChatState;
}) {
  const { token, days, available } = tool;
  const edit = state.leaveEdit?.token === token ? state.leaveEdit : undefined;
  const editing = tool.state === "draft" || !!edit;
  const draft = edit?.fields ?? tool.draft;
  if (!draft) return null;
  const open = latest && !!token;
  const expired =
    !!tool.expires_at && Date.parse(tool.expires_at) <= Date.now();
  const status =
    tool.state === "submitted"
      ? "Submitted for review · #" + tool.request_id
      : tool.state === "cancelled"
        ? "Cancelled · No request sent"
        : !latest
          ? "Previous draft · No request sent"
          : editing
            ? "Leave details"
            : "Review leave request";
  return (
    <section className="mt-3 w-full max-w-md rounded-xl border border-teal-100 bg-teal-50/50 p-3 sm:p-4 text-sm whitespace-normal space-y-3">
      <h3 className="font-semibold text-teal-900 flex gap-2 items-center">
        <CalendarDays className="shrink-0" size={17} />
        {status}
      </h3>
      {open && editing ? (
        <form
          className="space-y-3"
          onChange={(event) => {
            const field: EventTarget = event.target;
            if (!(
              field instanceof HTMLInputElement ||
              field instanceof HTMLSelectElement ||
              field instanceof HTMLTextAreaElement
            ))
              return;
            state.setLeaveEdit({
              token,
              fields: { ...draft, [field.name]: field.value },
            });
          }}
          onSubmit={(event) => {
            event.preventDefault();
            void state.decide({
              action: "review",
              token,
              application: Object.fromEntries(
                new FormData(event.currentTarget),
              ),
            });
          }}
        >
          <fieldset disabled={state.busy} className="space-y-3 min-w-0">
            <label className="block">
              Leave type
              <select
                className={input}
                name="leave_type"
                required
                defaultValue={draft.leave_type ?? ""}
              >
                <option value="" disabled>
                  Select type
                </option>
                {Object.entries(labels).map(([key, value]) => (
                  <option key={key} value={key}>
                    {value}
                  </option>
                ))}
              </select>
            </label>
            <div className="grid gap-2 grid-cols-[repeat(auto-fit,minmax(min(100%,9.5rem),1fr))]">
              <label className="min-w-0">
                Start date
                <input
                  className={input}
                  name="start_date"
                  type="date"
                  required
                  defaultValue={draft.start_date ?? ""}
                />
              </label>
              <label className="min-w-0">
                End date
                <input
                  className={input}
                  name="end_date"
                  type="date"
                  required
                  defaultValue={draft.end_date ?? ""}
                />
              </label>
            </div>
            <label className="block">
              Reason
              <textarea
                className={input}
                name="reason"
                required
                maxLength={500}
                rows={2}
                defaultValue={draft.reason ?? ""}
              />
            </label>
            <div className="flex flex-wrap gap-2">
              <Button type="submit">Check & review</Button>
              <Button
                type="button"
                variant="outline"
                onClick={() => state.decide({ action: "cancel", token })}
              >
                Cancel
              </Button>
            </div>
          </fieldset>
        </form>
      ) : (
        <>
          <div className="space-y-1">
            <p className="font-medium">
              {draft.leave_type && labels[draft.leave_type]}
              {days != null &&
                " · " + days + " working day" + (days === 1 ? "" : "s")}
            </p>
            {draft.start_date && (
              <p>
                {draft.start_date}
                {draft.end_date &&
                  draft.end_date !== draft.start_date &&
                  " – " + draft.end_date}
              </p>
            )}
            {draft.reason && (
              <p className="whitespace-pre-wrap">{draft.reason}</p>
            )}
          </div>
          {open && (
            <>
              <p className="text-slate-600">
                {expired
                  ? "Review expired. Edit and check again."
                  : available != null && days != null
                    ? "Available at review · " +
                      available +
                      " → " +
                      (available - days) +
                      " days after submission. Awaiting your confirmation."
                    : ""}
              </p>
              <div className="flex flex-wrap gap-2">
                {!expired && (
                  <Button
                    disabled={state.busy}
                    onClick={() => state.decide({ action: "confirm", token })}
                  >
                    Confirm & submit
                  </Button>
                )}
                <Button
                  disabled={state.busy}
                  variant="outline"
                  onClick={() => state.setLeaveEdit({ token, fields: draft })}
                >
                  Edit
                </Button>
                <Button
                  disabled={state.busy}
                  variant="outline"
                  onClick={() => state.decide({ action: "cancel", token })}
                >
                  Cancel
                </Button>
              </div>
            </>
          )}
          {tool.state === "submitted" && (
            <a
              href="#leave"
              className="inline-block font-semibold text-teal-800 underline"
            >
              View leave requests
            </a>
          )}
        </>
      )}
    </section>
  );
}
