export const genres =
  "Action Adventure Animation Children's Comedy Crime Documentary Drama Fantasy Film-Noir Horror Musical Mystery Romance Sci-Fi Thriller War Western".split(
    " ",
  );
export const demo = import.meta.env.MODE === "demo";
export const key = demo ? "isle.sample" : "isle.token";
export async function request(path, method = "GET", body) {
  if (demo) return (await import("./sample.js")).sample(path, method, body);
  const token = sessionStorage[key];
  const headers = body ? { "Content-Type": "application/json" } : {};
  if (token && !path.startsWith("/auth/l") && !path.startsWith("/auth/r"))
    headers.Authorization = "Bearer " + token;
  const r = await fetch("/api" + path, {
    method,
    headers,
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(12000),
  });
  const data = await r.json().catch(() => null);
  if (!r.ok || !data)
    throw Object.assign(
      new Error(data?.message || "服务暂不可用，请检查接口连接"),
      { status: r.status },
    );
  return data;
}
