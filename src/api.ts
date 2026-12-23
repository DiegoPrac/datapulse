export type Dataset = {
  id: number;
  name: string;
  job: number;
  bytes: number;
  format: string;
  created: string;
  state: string;
  processed: number;
  duplicates: number;
  invalid: number;
  missing: number;
  seconds: number | null;
  log: string;
};
export type Overview = { items: Dataset[]; user: { email: string; admin: boolean } };
export type Report = {
  id: number;
  processed: number;
  quality: number | null;
  completeness: number | null;
  log: string;
  state: string;
};
export type Result = {
  rows: { seq: number; row_data: Record<string, string>; reason: string }[];
  trend: { month: string; value: number }[];
  categories: { category: string; n: number }[];
  stats: { n: number; mean: number | null; total: number | null };
};
export async function api<T>(url: string, method = "GET", value?: object): Promise<T> {
  const form = value instanceof FormData;
  const response = await fetch("/api/" + url, {
    method,
    headers: { "X-Pulse": "1", ...(!form && value ? { "Content-Type": "application/json" } : {}) },
    body: form ? value : value ? JSON.stringify(value) : undefined,
  });
  if (!response.ok) {
    const detail = (await response.json().catch(() => ({}))).detail;
    throw Error(
      response.status === 401
        ? "Please sign in"
        : typeof detail === "string"
          ? detail
          : "Check the values and try again",
    );
  }
  return response.json();
}
export const fmt = (n: number) =>
  new Intl.NumberFormat("en-US", { maximumFractionDigits: 2 }).format(n);
