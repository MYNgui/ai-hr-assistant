import { request as api } from "./api";
export type Profile = {
  employee_id: string;
  full_name: string;
  email: string;
  phone_number: string | null;
  department: string;
  job_position: string;
  date_joined: string;
  employment_status: "active" | "inactive";
};
export type Employee = Profile & { id: number };
const url = "/api/employees";
function request(path: string, method?: string, data?: Profile) {
  return api(url + path, method, data);
}
export const employees = {
  get: (id: number): Promise<Employee> => request("/" + id),
  list: (): Promise<Employee[]> => request(""),
  save: (data: Profile, id?: number): Promise<Employee> =>
    id ? request("/" + id, "PUT", data) : request("", "POST", data),
  remove: (id: number): Promise<void> => request("/" + id, "DELETE"),
};
