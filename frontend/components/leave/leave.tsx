import { useEffect, useState, type ReactNode } from "react";
import {
  CalendarDays,
  HeartPulse,
  Clock3,
  Plus,
  Pencil,
  RefreshCw,
} from "lucide-react";
import { employees, type Employee } from "@/lib/employees";
import { labels, leaveApi, type LeaveRow, type Balance } from "@/lib/leave";
import { Button } from "../ui/button";
import { LeaveDialog, type Action } from "./dialog";

const icons = { annual: CalendarDays, medical: HeartPulse, advanced: Clock3 };
const badges = {
  approved: "bg-emerald-50 text-emerald-800",
  pending: "bg-amber-50 text-amber-900",
  rejected: "bg-red-50 text-red-800",
};
const today = new Date().getFullYear();
const selectStyle =
  "h-10 border border-slate-200 bg-white px-3 rounded-lg text-sm max-w-full";
const dateLabel = (date: string) =>
  new Date(date).toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });

export function Leave({
  staff,
  children,
  suspended,
}: {
  staff: boolean;
  children: ReactNode;
  suspended: boolean;
}) {
  const [year, setYear] = useState(today);
  const [person, setPerson] = useState("");
  const [people, setPeople] = useState<Employee[]>([]);
  const [rows, setRows] = useState<LeaveRow[]>([]);
  const [balances, setBalances] = useState<Balance[]>([]);
  const [filter, setFilter] = useState("all");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(true);
  const [revision, setRevision] = useState(0);
  const [action, setAction] = useState<Action>();
  function refresh() {
    setBusy(true);
    setRevision((n) => n + 1);
  }
  useEffect(() => {
    window.addEventListener("leave-submitted", refresh);
    return () => window.removeEventListener("leave-submitted", refresh);
  }, []);
  useEffect(() => {
    let active = true;
    setError("");
    const query = "?year=" + year + (person ? "&employee_id=" + person : "");
    Promise.all([
      leaveApi.history(query),
      staff && !person ? Promise.resolve([]) : leaveApi.balances(query),
      staff ? employees.list() : Promise.resolve([]),
    ])
      .then(([history, summary, list]) => {
        if (active) {
          setRows(history);
          setBalances(summary);
          setPeople(list);
        }
      })
      .catch((e) => {
        if (active) setError(e.message);
      })
      .finally(() => {
        if (active) setBusy(false);
      });
    return () => {
      active = false;
    };
  }, [staff, person, year, revision]);
  const visible = rows.filter((r) => filter === "all" || r.status === filter);
  return (
    <main className="max-w-7xl px-5 md:px-6 2xl:px-10 mx-auto py-9">
      <div className="flex justify-between gap-5 items-start sm:items-center flex-wrap mb-7">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">
            {staff ? "Leave management" : "My leave"}
          </h1>
          <p className="mt-2 text-sm text-slate-500">
            {staff
              ? "Review requests or select an employee to manage allowances."
              : "Pending requests reserve days until reviewed."}
          </p>
        </div>
        <div className="flex flex-wrap gap-2 items-center max-w-full">
          {staff && (
            <select
              aria-label="Employee"
              value={person}
              className={selectStyle}
              onChange={(e) => {
                setBusy(true);
                setPerson(e.target.value);
                setFilter("all");
              }}
            >
              <option value="">All employees</option>
              {people.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.full_name} · {p.employee_id}
                </option>
              ))}
            </select>
          )}
          <input
            type="number"
            className={selectStyle + " w-24"}
            aria-label="Leave year"
            min={1900}
            max={9998}
            key={year}
            defaultValue={year}
            onKeyDown={(e) => {
              if (e.key === "Enter") e.currentTarget.blur();
            }}
            onBlur={(e) => {
              const n = e.target.valueAsNumber;
              if (Number.isInteger(n) && n >= 1900 && n <= 9998 && year !== n) {
                setBusy(true);
                setYear(n);
              } else e.target.value = String(year);
            }}
          />
          <Button
            variant="outline"
            aria-label="Refresh"
            disabled={busy}
            className="px-3"
            onClick={refresh}
          >
            <RefreshCw size={16} />
          </Button>
          {!staff && (
            <Button
              disabled={busy || !!error}
              onClick={() => setAction({ mode: "Apply for leave" })}
            >
              <Plus size={17} />
              Apply for leave
            </Button>
          )}
        </div>
      </div>
      {busy ? (
        <p>Loading leave…</p>
      ) : error ? (
        <p role="alert" className="text-red-700">
          {error}
        </p>
      ) : (
        <>
          {balances.length > 0 && (
            <section className="grid md:grid-cols-3 gap-4 mb-7">
              {balances.map((b) => {
                const Icon = icons[b.leave_type];
                return (
                  <article
                    key={b.leave_type}
                    className="bg-white border border-slate-200 rounded-xl p-5 shadow-xs"
                  >
                    <div className="flex items-center gap-2 font-semibold">
                      <Icon className="text-teal-700" size={18} />
                      {labels[b.leave_type]}
                      {staff && (
                        <Button
                          variant="ghost"
                          className="ml-auto"
                          aria-label={"Edit " + labels[b.leave_type]}
                          onClick={() =>
                            setAction({ mode: "Edit allowance", balance: b })
                          }
                        >
                          <Pencil size={15} />
                        </Button>
                      )}
                    </div>
                    <div className="mt-4 text-sm text-slate-500">
                      <strong className="text-3xl text-slate-900">
                        {b.available}
                      </strong>{" "}
                      of {b.entitlement} days available
                    </div>
                    <div className="flex overflow-hidden h-1.5 rounded-full bg-slate-100 my-3">
                      <div
                        className="bg-teal-600"
                        style={{
                          width:
                            (100 * b.approved) / (b.entitlement || 1) + "%",
                        }}
                      />
                      <div
                        className="bg-amber-400"
                        style={{
                          width: (100 * b.pending) / (b.entitlement || 1) + "%",
                        }}
                      />
                    </div>
                    <p className="text-xs text-slate-600">
                      {b.approved} approved · {b.pending} pending
                    </p>
                  </article>
                );
              })}
            </section>
          )}
          <section className="rounded-xl border border-slate-200 bg-white shadow-xs">
            <div className="flex gap-3 items-center flex-wrap justify-between p-5">
              <h2 className="font-semibold text-lg">Leave requests</h2>
              <select
                aria-label="Status"
                className={selectStyle + " capitalize"}
                value={filter}
                onChange={(e) => setFilter(e.target.value)}
              >
                {["all", "pending", "approved", "rejected"].map((s) => (
                  <option key={s} value={s}>
                    {s} (
                    {rows.filter((r) => s === "all" || r.status === s).length})
                  </option>
                ))}
              </select>
            </div>
            {!visible.length && (
              <p className="border-t border-slate-100 text-center py-12 text-slate-500 text-sm">
                No {filter === "all" ? "" : filter + " "}requests for {year}.
              </p>
            )}
            {visible.map((r) => (
              <article
                key={r.id}
                className="px-5 py-5 border-t border-slate-100 flex flex-wrap gap-4 items-center"
              >
                <div className="flex-1 min-w-[180px] break-words">
                  {staff && (
                    <div className="font-semibold mb-1">
                      {r.employee_name}{" "}
                      <span className="text-slate-500 text-xs font-normal">
                        {r.employee_code}
                      </span>
                    </div>
                  )}
                  <div className="text-sm font-semibold">
                    {labels[r.leave_type]} · {r.days}{" "}
                    {r.days === 1 ? "day" : "days"}
                  </div>
                  <div className="text-sm text-slate-600 mt-1">
                    {dateLabel(r.start_date)}
                    {r.end_date !== r.start_date &&
                      " – " + dateLabel(r.end_date)}
                  </div>
                  <p className="text-sm whitespace-pre-wrap mt-2">{r.reason}</p>
                  <p className="text-xs text-slate-500 mt-2">
                    Submitted {dateLabel(r.created_at)}
                    {r.reviewed_at &&
                      " · Reviewed by " +
                        r.reviewer_email +
                        " on " +
                        dateLabel(r.reviewed_at)}
                  </p>
                  {r.comment && (
                    <p className="text-sm mt-2 text-slate-700 whitespace-pre-wrap">
                      Reviewer note: {r.comment}
                    </p>
                  )}
                </div>
                <span
                  className={
                    "text-xs capitalize rounded-full px-3 py-1 font-semibold " +
                    badges[r.status]
                  }
                >
                  {r.status}
                </span>
                {staff && r.status === "pending" && (
                  <div className="flex gap-2">
                    <Button
                      variant="outline"
                      className="text-red-700"
                      onClick={() => setAction({ mode: "Reject", row: r })}
                    >
                      Reject
                    </Button>
                    <Button
                      onClick={() => setAction({ mode: "Approve", row: r })}
                    >
                      Approve
                    </Button>
                  </div>
                )}
              </article>
            ))}
          </section>
        </>
      )}
      {action?.mode !== "Apply for leave" && children}
      {action && (
        <LeaveDialog
          suspended={suspended}
          action={action}
          year={year}
          balances={balances}
          employee={person}
          close={() => setAction(undefined)}
          done={() => {
            setAction(undefined);
            setFilter("all");
            refresh();
          }}
        >
          {action.mode === "Apply for leave" && children}
        </LeaveDialog>
      )}
    </main>
  );
}
