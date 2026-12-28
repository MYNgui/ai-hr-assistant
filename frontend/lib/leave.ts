import { request } from "./api";
export const labels = {
  annual: "Annual leave",
  medical: "Medical leave",
  advanced: "Advanced leave",
};
export type Kind = keyof typeof labels;
export type Balance = {
  leave_type: Kind;
  entitlement: number;
  approved: number;
  pending: number;
  available: number;
};
export type LeaveRow = {
  id: number;
  employee_name: string;
  employee_id: number;
  employee_code: string;
  leave_type: Kind;
  start_date: string;
  end_date: string;
  days: number;
  reason: string;
  status: "pending" | "approved" | "rejected";
  comment: string | null;
  reviewer_email: string | null;
  created_at: string;
  reviewed_at: string | null;
};
const root = "/api/leave";
export const leaveApi = {
  balances: (query: string): Promise<Balance[]> =>
    request(root + "/balances" + query),
  history: (query: string): Promise<LeaveRow[]> =>
    request(root + "/requests" + query),
  apply: (data: FormData) =>
    request(root + "/requests", "POST", Object.fromEntries(data)),
  review: (id: number, status: string, comment: string) =>
    request(root + "/requests/" + id + "/review", "POST", { status, comment }),
  quota: (employee: string, year: number, kind: Kind, days: number) =>
    request(
      root + "/entitlements/" + employee + "/" + kind + "?year=" + year,
      "PUT",
      { days },
    ),
};
export function countDays(start: string, end: string) {
  if (!start || !end || end < start || start.slice(0, 4) !== end.slice(0, 4))
    return 0;
  let count = 0;
  for (
    let d = new Date(start);
    d <= new Date(end);
    d.setUTCDate(d.getUTCDate() + 1)
  ) {
    if (d.getUTCDay() !== 0 && d.getUTCDay() !== 6) count++;
  }
  return count;
}
