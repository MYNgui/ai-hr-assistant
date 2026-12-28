export async function request(path: string, method = "GET", data?: unknown) {
  const response = await fetch(path, {
    method,
    cache: "no-store",
    headers: {
      "X-HR-Request": "1",
      ...(data && !(data instanceof FormData)
        ? { "Content-Type": "application/json" }
        : {}),
    },
    body: data instanceof FormData ? data : JSON.stringify(data),
  });
  if (response.status === 401) window.dispatchEvent(new Event("session-ended"));
  if (!response.ok) {
    const { detail } = await response.json().catch(() => ({}));
    if (Array.isArray(detail))
      throw new Error(
        detail
          .map(
            (e) =>
              (e.loc.length > 1
                ? e.loc.at(-1).replaceAll("_", " ") + ": "
                : "") + e.msg.replace("Value error, ", ""),
          )
          .join(". "),
      );
    throw new Error(detail || "Unable to reach the service. Please retry.");
  }
  if (response.status !== 204) return response.json();
}
