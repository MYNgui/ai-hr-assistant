"use client";
import { useEffect, useState } from "react";
import {
  Plus,
  Search,
  Pencil,
  Trash2,
  ChevronRight,
  ChevronLeft,
  SlidersHorizontal,
} from "lucide-react";
import { employees, type Employee } from "@/lib/employees";
import { EmployeeDialog, type Action } from "@/components/employee-dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

const colors = [
  "bg-indigo-100 text-indigo-800",
  "bg-orange-100 text-orange-900",
  "bg-sky-100 text-sky-800",
  "bg-purple-100 text-purple-800",
  "bg-teal-100 text-teal-800",
];
const size = 8;
export function Directory({ admin }: { admin: boolean }) {
  const [rows, setRows] = useState<Employee[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("All");
  const [department, setDepartment] = useState("");
  const [page, setPage] = useState(1);
  const [action, setAction] = useState<Action>();
  useEffect(() => {
    let active = true;
    employees
      .list()
      .then((data) => {
        if (active) setRows(data);
      })
      .catch(() => {
        if (active) setError(true);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);
  const departments = Array.from(new Set(rows.map((r) => r.department))).sort();
  const matches = rows.filter(
    (r) =>
      (!department || department === r.department) &&
      (status === "All" || r.employment_status === status.toLowerCase()) &&
      [
        r.full_name,
        r.employee_id,
        r.email,
        r.job_position,
        r.department,
        r.phone_number,
      ].some((v) => v?.toLowerCase().includes(query.trim().toLowerCase())),
  );
  const current = Math.min(page, Math.max(1, Math.ceil(matches.length / size)));
  const start = (current - 1) * size;
  function reset() {
    setQuery("");
    setDepartment("");
    setPage(1);
    setStatus("All");
  }
  function done(record: Employee, deleted: boolean) {
    if (deleted) setRows(rows.filter((r) => r.id !== record.id));
    else if (action?.kind === "Edit")
      setRows(rows.map((r) => (r.id === record.id ? record : r)));
    else {
      setRows([record, ...rows]);
      reset();
    }
    if (!rows.some((r) => r.id !== record.id && r.department === department))
      setDepartment("");
    setAction(undefined);
  }
  return (
    <>
      <main className="max-w-7xl px-5 md:px-6 2xl:px-10 mx-auto py-10">
        <div className="flex items-start sm:items-center justify-between flex-col sm:flex-row gap-5 mb-8">
          <div>
            <h1 className="text-3xl font-bold tracking-tight">
              Employee directory
            </h1>
            <p className="mt-2 text-sm text-slate-500">
              Manage employee profiles and employment status.
            </p>
          </div>
          <Button
            disabled={loading || error}
            onClick={() => setAction({ kind: "Add" })}
          >
            <Plus size={18} />
            Add employee
          </Button>
        </div>
        <div className="flex gap-6 mb-5 border-b border-slate-200">
          {["All", "Active", "Inactive"].map((s) => (
            <button
              key={s}
              aria-pressed={s === status}
              onClick={() => {
                setStatus(s);
                setPage(1);
              }}
              className="text-sm font-medium pb-3 text-slate-500 border-b-2 border-transparent aria-pressed:text-teal-800 aria-pressed:border-teal-700"
            >
              {s}{" "}
              <span className="rounded-md ml-1 px-1.5 py-0.5 bg-slate-200/60 text-xs">
                {
                  rows.filter(
                    (r) =>
                      s === "All" || r.employment_status === s.toLowerCase(),
                  ).length
                }
              </span>
            </button>
          ))}
        </div>
        <section className="bg-white shadow-xs rounded-xl border border-slate-200 overflow-hidden">
          <div className="flex flex-wrap justify-between gap-3 p-4">
            <div className="relative w-full sm:max-w-sm">
              <Search
                size={17}
                className="absolute left-3 top-3 text-slate-400"
              />
              <Input
                type="search"
                className="pl-10 h-10"
                placeholder="Search by name, ID, email or position"
                aria-label="Search employees"
                value={query}
                onChange={(e) => {
                  setQuery(e.target.value);
                  setPage(1);
                }}
              />
            </div>
            <label className="flex items-center gap-2 border border-slate-200 text-sm font-medium px-3 rounded-lg h-10 max-w-full">
              <SlidersHorizontal size={15} />
              <select
                className="min-w-0 max-w-52"
                aria-label="Department"
                value={department}
                onChange={(e) => {
                  setDepartment(e.target.value);
                  setPage(1);
                }}
              >
                <option value="">All departments</option>
                {departments.map((d) => (
                  <option key={d}>{d}</option>
                ))}
              </select>
            </label>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[970px]">
              <thead className="bg-slate-50 border-t border-slate-100">
                <tr>
                  {[
                    "Employee",
                    "Employee ID",
                    "Department",
                    "Job position",
                    "Date joined",
                    "Status",
                    "Actions",
                  ].map((label) => (
                    <th key={label}>{label}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {matches.slice(start, start + size).map((r) => (
                  <tr key={r.id} className="hover:bg-slate-50/70">
                    <td>
                      <div className="flex items-center gap-3">
                        <span
                          className={
                            "grid place-items-center rounded-full size-10 shrink-0 text-[13px] font-semibold " +
                            colors[r.id % colors.length]
                          }
                        >
                          {r.full_name
                            .split(/\s+/)
                            .slice(0, 2)
                            .map((n) => n[0])
                            .join("")
                            .toUpperCase()}
                        </span>
                        <div>
                          <button
                            className="text-left font-semibold hover:text-teal-800 hover:underline"
                            onClick={() =>
                              setAction({ kind: "Edit", employee: r })
                            }
                          >
                            {r.full_name}
                          </button>
                          <p className="text-xs mt-0.5 text-slate-500">
                            {r.email}
                          </p>
                        </div>
                      </div>
                    </td>
                    <td className="text-slate-500">{r.employee_id}</td>
                    <td>{r.department}</td>
                    <td>{r.job_position}</td>
                    <td className="whitespace-nowrap">
                      {new Date(r.date_joined + "T00:00:00").toLocaleDateString(
                        "en-GB",
                        { day: "2-digit", month: "short", year: "numeric" },
                      )}
                    </td>
                    <td>
                      <span
                        className={
                          "inline-flex items-center gap-1.5 capitalize rounded-full text-xs font-medium px-2.5 py-1 " +
                          (r.employment_status === "active"
                            ? "bg-emerald-50 text-emerald-800"
                            : "bg-slate-100 text-slate-600")
                        }
                      >
                        <span className="size-1.5 rounded-full bg-current" />
                        {r.employment_status}
                      </span>
                    </td>
                    <td className="whitespace-nowrap">
                      <Button
                        variant="ghost"
                        aria-label={"Edit " + r.full_name}
                        onClick={() => setAction({ kind: "Edit", employee: r })}
                      >
                        <Pencil size={16} />
                      </Button>
                      {admin && (
                        <Button
                          variant="ghost"
                          className="hover:text-red-700"
                          aria-label={"Delete " + r.full_name}
                          onClick={() =>
                            setAction({ kind: "Delete", employee: r })
                          }
                        >
                          <Trash2 size={16} />
                        </Button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {!matches.length && (
            <div className="p-12 text-center text-slate-500">
              {loading ? (
                "Loading employees…"
              ) : error ? (
                <>
                  Could not load employees.{" "}
                  <button
                    className="underline"
                    onClick={() => location.reload()}
                  >
                    Retry
                  </button>
                </>
              ) : rows.length ? (
                <>
                  No matching employees.{" "}
                  <button className="underline" onClick={reset}>
                    Clear filters
                  </button>
                </>
              ) : (
                "Add your first employee to get started."
              )}
            </div>
          )}
          <footer className="flex justify-between items-center border-t border-slate-100 px-5 py-3 text-sm text-slate-500">
            {matches.length ? start + 1 : 0}–
            {Math.min(start + size, matches.length)} of {matches.length}{" "}
            employees
            <div className="flex items-center gap-2">
              <Button
                variant="outline"
                className="size-8 p-0"
                aria-label="Previous page"
                disabled={current === 1}
                onClick={() => setPage(current - 1)}
              >
                <ChevronLeft size={16} />
              </Button>
              {current}
              <Button
                variant="outline"
                className="size-8 p-0"
                aria-label="Next page"
                disabled={start + size >= matches.length}
                onClick={() => setPage(current + 1)}
              >
                <ChevronRight size={16} />
              </Button>
            </div>
          </footer>
        </section>
      </main>
      {action && (
        <EmployeeDialog
          action={action}
          close={() => setAction(undefined)}
          done={done}
        />
      )}
    </>
  );
}
