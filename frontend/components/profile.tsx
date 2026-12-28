import { useEffect, useState } from "react";
import { employees, type Employee } from "@/lib/employees";

export function Profile({ id }: { id: number }) {
  const [record, setRecord] = useState<Employee>();
  const [error, setError] = useState(false);
  useEffect(() => {
    employees
      .get(id)
      .then(setRecord)
      .catch(() => setError(true));
  }, [id]);
  return (
    <main className="max-w-3xl px-5 mx-auto py-10">
      <h1 className="text-3xl font-bold tracking-tight mb-6">My profile</h1>
      {record ? (
        <section className="rounded-xl border border-slate-200 bg-white shadow-xs overflow-hidden">
          <div className="bg-teal-800 p-7 text-white">
            <h2 className="font-semibold text-2xl">{record.full_name}</h2>
            <p className="mt-1">{record.job_position}</p>
          </div>
          <dl className="grid sm:grid-cols-2 gap-7 p-7">
            {Object.entries({
              "Employee ID": record.employee_id,
              Department: record.department,
              Email: record.email,
              Phone: record.phone_number || "—",
              "Date joined": record.date_joined,
              Status: record.employment_status,
            }).map(([key, value]) => (
              <div key={key}>
                <dt className="text-sm text-slate-500 mb-1">{key}</dt>
                <dd className="break-all font-medium">{value}</dd>
              </div>
            ))}
          </dl>
        </section>
      ) : error ? (
        "Could not load profile. Please refresh."
      ) : (
        "Loading profile…"
      )}
    </main>
  );
}
