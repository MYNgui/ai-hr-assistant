import {
  useLayoutEffect,
  type ReactNode,
  useRef,
  useState,
  type FormEvent,
} from "react";
import { X } from "lucide-react";
import { Button } from "../ui/button";
import { Input } from "../ui/input";
import {
  leaveApi,
  labels,
  countDays,
  type Kind,
  type LeaveRow,
  type Balance,
} from "@/lib/leave";

export type Action =
  | { mode: "Apply for leave" }
  | { mode: "Edit allowance"; balance: Balance }
  | { mode: "Approve" | "Reject"; row: LeaveRow };
const field =
  "block w-full border border-slate-200 rounded-lg p-2.5 mt-2 font-normal";
export function LeaveDialog({
  children,
  suspended,
  action,
  year,
  employee,
  balances,
  close,
  done,
}: {
  children: ReactNode;
  suspended: boolean;
  action: Action;
  year: number;
  employee: string;
  balances: Balance[];
  close: () => void;
  done: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [kind, setKind] = useState<Kind>("annual");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const days = countDays(start, end);
  const available = balances.find((b) => b.leave_type === kind)?.available ?? 0;
  const reject = action.mode === "Reject";
  // Suspend the native modal without unmounting the in-progress form.
  useLayoutEffect(() => {
    const element = dialog.current!;
    if (!suspended) element.showModal();
    return () => element.close();
  }, [suspended]);
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const data = new FormData(e.currentTarget);
    setBusy(true);
    try {
      if (action.mode === "Apply for leave") await leaveApi.apply(data);
      else if (action.mode === "Edit allowance")
        await leaveApi.quota(
          employee,
          year,
          action.balance.leave_type,
          Number(data.get("days")),
        );
      else
        await leaveApi.review(
          action.row.id,
          reject ? "rejected" : "approved",
          String(data.get("comment")),
        );
      done();
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  }
  return (
    <dialog
      ref={dialog}
      className="w-[94vw] max-w-md rounded-2xl shadow-xl p-6"
      aria-labelledby="leave-title"
      onCancel={(e) => {
        e.preventDefault();
        if (!busy) close();
      }}
    >
      <form className="space-y-5 text-sm font-medium" onSubmit={submit}>
        <div className="flex justify-between items-center">
          <h2 className="text-xl font-semibold" id="leave-title">
            {action.mode}
          </h2>
          <Button
            type="button"
            variant="ghost"
            disabled={busy}
            aria-label="Close"
            onClick={close}
          >
            <X size={18} />
          </Button>
        </div>
        {action.mode === "Apply for leave" ? (
          <>
            <label className="block">
              Leave type
              <select
                name="leave_type"
                className={field}
                value={kind}
                onChange={(e) => setKind(e.target.value as Kind)}
              >
                {balances.map((b) => (
                  <option key={b.leave_type} value={b.leave_type}>
                    {labels[b.leave_type]} · {b.available} available
                  </option>
                ))}
              </select>
            </label>
            <div className="grid gap-3 sm:grid-cols-2">
              <label>
                Start date
                <Input
                  name="start_date"
                  type="date"
                  className="mt-2"
                  required
                  min={year + "-01-01"}
                  max={year + "-12-31"}
                  value={start}
                  onChange={(e) => {
                    setStart(e.target.value);
                    if (end < e.target.value) setEnd(e.target.value);
                  }}
                />
              </label>
              <label>
                End date
                <Input
                  name="end_date"
                  type="date"
                  className="mt-2"
                  required
                  min={start || year + "-01-01"}
                  max={year + "-12-31"}
                  value={end}
                  onChange={(e) => setEnd(e.target.value)}
                />
              </label>
            </div>
            <p className="bg-teal-50 text-teal-900 rounded-lg p-3">
              {days} working days · Monday to Friday
              {days > available
                ? " · Exceeds balance"
                : start && end && !days
                  ? " · Include a weekday"
                  : ""}
            </p>
            <label className="block">
              Reason
              <textarea
                className={field}
                required
                maxLength={500}
                name="reason"
                rows={3}
              />
            </label>
          </>
        ) : action.mode === "Edit allowance" ? (
          <>
            <p>
              {labels[action.balance.leave_type]} · {year}
            </p>
            <label className="block">
              Total days
              <Input
                name="days"
                className="mt-2"
                type="number"
                min={action.balance.pending + action.balance.approved}
                max={366}
                required
                defaultValue={action.balance.entitlement}
              />
            </label>
            <p className="text-slate-500">
              {action.balance.approved} approved · {action.balance.pending}{" "}
              pending
            </p>
          </>
        ) : (
          <>
            <p className="break-words">
              {action.row.employee_name} · {labels[action.row.leave_type]}
              <br />
              {action.row.start_date} – {action.row.end_date} ·{" "}
              {action.row.days} days
            </p>
            <p className="p-3 rounded-lg bg-slate-50 whitespace-pre-wrap break-words">
              {action.row.reason}
            </p>
            <label className="block">
              {reject ? "Reason for rejection" : "Comment (optional)"}
              <textarea
                className={field}
                name="comment"
                required={reject}
                maxLength={500}
                rows={3}
              />
            </label>
          </>
        )}
        {error && (
          <p role="alert" className="text-red-700">
            {error}
          </p>
        )}
        <div className="flex justify-end gap-2">
          <Button
            type="button"
            disabled={busy}
            variant="outline"
            onClick={close}
          >
            Cancel
          </Button>
          <Button
            disabled={
              busy ||
              (action.mode === "Apply for leave" && (!days || days > available))
            }
            variant={reject ? "destructive" : "default"}
          >
            {busy
              ? "Saving…"
              : action.mode === "Apply for leave"
                ? "Submit request"
                : action.mode === "Edit allowance"
                  ? "Save allowance"
                  : "Confirm " + action.mode.toLowerCase()}
          </Button>
        </div>
      </form>
      {children}
    </dialog>
  );
}
