import { useEffect, useRef, useState, type FormEvent } from "react";
import { X } from "lucide-react";
import { employees, type Employee, type Profile } from "@/lib/employees";
import { Input } from "./ui/input";
import { Button } from "./ui/button";

export type Action =
  | { kind: "Add"; employee?: never }
  | { kind: "Edit" | "Delete"; employee: Employee };
const fields = [
  ["full_name", "Full name", "text", 120],
  ["employee_id", "Employee ID", "text", 32],
  ["email", "Email", "email", 254],
  ["phone_number", "Phone number (optional)", "tel", 30],
  ["department", "Department", "text", 80],
  ["job_position", "Job position", "text", 100],
  ["date_joined", "Date joined", "date", 10],
] as const;

export function EmployeeDialog({
  action,
  close,
  done,
}: {
  action: Action;
  close: () => void;
  done: (record: Employee, deleted: boolean) => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const { employee, kind } = action;
  const deleting = kind === "Delete";
  useEffect(() => {
    dialog.current?.showModal();
  }, []);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    try {
      if (deleting) {
        await employees.remove(employee.id);
        done(employee, true);
      } else {
        const data = Object.fromEntries(form) as Profile;
        data.phone_number = data.phone_number?.trim() || null;
        done(await employees.save(data, employee?.id), false);
      }
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  }
  return (
    <dialog
      aria-labelledby="heading"
      ref={dialog}
      onCancel={(e) => {
        e.preventDefault();
        if (!busy) close();
      }}
      className="w-[94vw] max-w-xl rounded-2xl p-6 shadow-xl"
    >
      <form onSubmit={submit}>
        <div className="mb-5 flex items-center justify-between">
          <h2 id="heading" className="font-semibold text-xl">
            {kind} employee
          </h2>
          <Button
            type="button"
            variant="ghost"
            disabled={busy}
            onClick={close}
            aria-label="Close"
          >
            <X size={18} />
          </Button>
        </div>
        {deleting ? (
          <p className="break-words">
            Permanently delete <strong>{employee.full_name}</strong> (
            {employee.employee_id})? This cannot be undone.
          </p>
        ) : (
          <div className="grid sm:grid-cols-2 gap-4 text-sm font-medium">
            {fields.map(([key, label, type, max]) => (
              <label key={key}>
                {label}
                <Input
                  className="mt-1.5 h-10"
                  name={key}
                  type={type}
                  maxLength={max}
                  required={key !== "phone_number"}
                  defaultValue={employee?.[key] ?? ""}
                />
              </label>
            ))}
            <label>
              Employment status
              <select
                className="mt-1.5 block w-full border border-slate-200 rounded-md px-2 h-10"
                name="employment_status"
                defaultValue={employee?.employment_status}
              >
                <option value="active">Active</option>
                <option value="inactive">Inactive</option>
              </select>
            </label>
          </div>
        )}
        {error && (
          <p role="alert" className="mt-4 text-sm text-red-700">
            {error}
          </p>
        )}
        <div className="flex justify-end gap-3 mt-7">
          <Button
            type="button"
            disabled={busy}
            variant="outline"
            onClick={close}
          >
            Cancel
          </Button>
          <Button
            disabled={busy}
            variant={deleting ? "destructive" : "default"}
          >
            {busy
              ? "Working…"
              : deleting
                ? "Delete"
                : kind === "Add"
                  ? "Add employee"
                  : "Save changes"}
          </Button>
        </div>
      </form>
    </dialog>
  );
}
