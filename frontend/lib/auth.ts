export type Identity = {
  email: string;
  role: "admin" | "hr" | "employee";
  employee_id: number | null;
};
export async function auth(
  action: "login" | "logout" | "me",
  data?: { email: string; password: string },
): Promise<Identity | null> {
  const response = await fetch("/api/auth/" + action, {
    method: action === "me" ? "GET" : "POST",
    cache: "no-store",
    headers: { "X-HR-Request": "1", "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  if (response.status === 204 || (action === "me" && response.status === 401))
    return null;
  if (!response.ok)
    throw new Error(
      response.status === 401 || response.status === 422
        ? "Invalid email or password."
        : "Unable to reach the service. Please try again.",
    );
  return response.json();
}
