import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Activity,
  Database,
  SunMoon,
  LogOut,
  History,
  Upload,
  FileText,
  LayoutDashboard,
  Plus,
} from "lucide-react";
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  BarChart,
  Bar,
  CartesianGrid,
  XAxis,
  YAxis,
  Tooltip,
} from "recharts";
import { api, fmt, type Overview, type Report, type Result } from "./api";
import "./styles.css";

const logo = (
  <strong className="brand">
    <Activity size={30} />
    DataPulse
  </strong>
);
function App() {
  const [db, set] = useState<Overview>(),
    [err, error] = useState(""),
    [loading, wait] = useState(true),
    [signup, register] = useState(false);
  const [id, select] = useState(0),
    [tab, go] = useState("Overview"),
    [night, theme] = useState(false);
  const [result, show] = useState<Result>(),
    [reports, log] = useState<Report[]>([]),
    [q, search] = useState(""),
    [cat, filter] = useState(""),
    [status, include] = useState("all"),
    [sort, order] = useState("source"),
    [page, jump] = useState(1);
  const [admin, counts] = useState<{ state: string; jobs: number }[]>([]);
  const active = db?.items.find((x) => x.id === id) ?? db?.items[0];
  const key = active?.id,
    base = "datasets/" + key;
  const params = new URLSearchParams({
    q,
    category: cat,
    status,
    sort,
    page: String(page),
  }).toString();
  const running = db?.items.some((x) => ["running", "queued"].includes(x.state));
  function reset() {
    jump(1);
    search("");
    filter("");
    include("all");
    order("source");
  }
  function fail(e: Error) {
    if (e.message === "Please sign in") set(undefined);
    else error(e.message);
  }
  async function reload() {
    try {
      set(await api<Overview>("datasets"));
    } catch (e) {
      fail(e as Error);
    } finally {
      wait(false);
    }
  }
  useEffect(() => {
    void reload();
  }, []);
  useEffect(() => {
    if (!running) return;
    const timer = setInterval(reload, 1400);
    return () => clearInterval(timer);
  }, [running]);
  useEffect(() => {
    let valid = true;
    show(undefined);
    log([]);
    if (key) {
      api<Report[]>(base + "/report")
        .then((r) => {
          if (valid) log(r);
        })
        .catch(fail);
      if (active?.state === "done")
        api<Result>(base + "/rows?" + params)
          .then((r) => {
            if (valid) show(r);
          })
          .catch(fail);
    }
    return () => {
      valid = false;
    };
  }, [params, key, active?.state, active?.job]);
  async function change(path: string, method = "POST", data?: object) {
    error("");
    try {
      const res = await api<{ id?: number }>(path, method, data);
      if (path === "logout") {
        set(undefined);
        select(0);
        register(false);
        go("Overview");
        reset();
        return;
      }
      if (res.id) {
        select(res.id);
        reset();
        go("Overview");
      }
      await reload();
    } catch (e) {
      fail(e as Error);
    }
  }
  const alert = err && (
    <p role="alert">
      {err} <button onClick={() => error("")}>Dismiss</button>
    </p>
  );
  if (loading) return <main>Opening workspace…</main>;
  if (!db)
    return (
      <main className="login">
        {logo}
        <h1>{signup ? "Create your workspace" : "Welcome back"}</h1>
        <p>Transform raw data into actionable insights.</p>
        {alert}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void change(
              "auth/" + (signup ? "register" : "login"),
              "POST",
              Object.fromEntries(new FormData(e.currentTarget)),
            );
          }}
        >
          <label>
            Email
            <input name="email" type="email" required />
          </label>
          <label>
            Password
            <input
              type="password"
              name="password"
              required
              minLength={12}
              maxLength={128}
              placeholder="At least 12 characters"
            />
          </label>
          <button className="primary">{signup ? "Register" : "Sign in"}</button>
        </form>
        <button
          onClick={() => {
            error("");
            register(!signup);
          }}
        >
          {signup ? "Back to sign in" : "Create account"}
        </button>
      </main>
    );
  const total = db.items.reduce((s, x) => s + x.processed, 0);
  const clean = active ? active.processed - active.duplicates - active.invalid : 0;
  const last = reports[0];
  const upload = (
    <label className="primary upload">
      <Upload size={16} />
      Import file
      <input
        aria-label="Upload CSV or JSON"
        type="file"
        accept=".csv,.json"
        onChange={(e) => {
          const file = e.target.files?.[0];
          if (file) {
            const f = new FormData();
            f.append("file", file);
            void change("datasets", "POST", f);
            e.target.value = "";
          }
        }}
      />
    </label>
  );
  const axis = { tick: { fontSize: 11, fill: "currentColor" }, axisLine: false, tickLine: false };
  const metrics = active
    ? ([
        ["Processed", active.processed],
        ["Accepted", clean],
        ["Duplicates", active.duplicates],
        ["Invalid", active.invalid],
        ["Missing cells", active.missing],
      ] as const)
    : [];
  return (
    <div className={"shell " + (night ? "night" : "")}>
      <aside>
        {logo}
        <small>WORKSPACE</small>
        {["Overview", "Datasets", "History", ...(db.user.admin ? ["Operations"] : [])].map(
          (x, i) => (
            <button
              key={x}
              className={tab === x ? "chosen" : ""}
              onClick={() => {
                go(x);
                if (x === "Operations") api<typeof admin>("admin").then(counts).catch(fail);
              }}
            >
              {[<LayoutDashboard />, <Database />, <History />, <Activity />][i]}
              {x}
            </button>
          ),
        )}
        <a href="/docs" target="_blank" rel="noreferrer">
          <FileText />
          API reference
        </a>
        <div className="bottom">
          <button onClick={() => theme(!night)}>
            <SunMoon />
            Change theme
          </button>
          <button onClick={() => change("logout")}>
            <LogOut />
            Sign out
          </button>
        </div>
      </aside>
      <main>
        <header>
          <div>
            <small>DATA QUALITY &nbsp; / &nbsp; {tab.toUpperCase()}</small>
            <h1>{tab === "Overview" ? "Transaction overview" : tab}</h1>
          </div>
          <div className="row">
            <button onClick={() => change("sample")}>
              <Plus size={16} />
              Load sample
            </button>
            {upload}
          </div>
        </header>
        {alert}
        <div className="row context">
          <select
            aria-label="Active dataset"
            value={key ?? ""}
            onChange={(e) => {
              select(+e.target.value);
              reset();
            }}
          >
            {db.items.map((x) => (
              <option key={x.id} value={x.id}>
                #{x.id} · {x.name}
              </option>
            ))}
          </select>
          <span>
            {db.items.length} {db.items.length === 1 ? "dataset" : "datasets"} · {fmt(total)}{" "}
            processed rows
          </span>
        </div>
        {tab === "Operations" && (
          <section>
            <h2>Job counts across accounts</h2>
            {admin.map((a) => (
              <p key={a.state}>
                {a.state} · {a.jobs}
              </p>
            ))}
          </section>
        )}
        {tab === "Datasets" && (
          <section>
            <h2>File library</h2>
            <p>CSV or JSON array · 20 MiB · 150,000 rows maximum</p>
            {db.items.map((x) => (
              <div className="row item" key={x.id}>
                <b>{x.name}</b>
                {x.format.toUpperCase()} · {fmt(x.bytes)} bytes · {x.state}
                <button
                  onClick={() => {
                    select(x.id);
                    reset();
                    go("Overview");
                  }}
                >
                  Open
                </button>
                <button
                  onClick={() => {
                    const name = prompt("New name", x.name);
                    if (name) void change("datasets/" + x.id, "PATCH", { name });
                  }}
                >
                  Rename
                </button>
                <button
                  onClick={() => {
                    if (confirm("Delete this file and its entire history?"))
                      void change("datasets/" + x.id, "DELETE");
                  }}
                >
                  Delete
                </button>
              </div>
            ))}
          </section>
        )}
        {tab === "History" && (
          <section>
            <h2>Processing attempts</h2>
            {reports.map((x) => (
              <p key={x.id}>
                #{x.id} · {x.state} · {x.processed} rows · {x.log}
              </p>
            ))}
            {active && (
              <a href={"/api/" + base + "/report"} download="report.json">
                Export report
              </a>
            )}
          </section>
        )}
        {!active && (
          <section className="empty">
            <Database size={42} />
            <h2>Explore your first dataset</h2>
            <p>
              Load 5,000 synthetic transactions or import your own CSV or JSON with the documented
              columns.
            </p>
            <button className="primary" onClick={() => change("sample")}>
              Try sample data
            </button>
          </section>
        )}
        {active && tab === "Overview" && (
          <>
            {active.state !== "done" ? (
              <section aria-live="polite">
                <h2>
                  {active.state} · {active.processed} rows
                </h2>
                <p>{active.log}</p>
                {active.state === "failed" ? (
                  <button onClick={() => change(base + "/retry")}>Retry</button>
                ) : (
                  <progress />
                )}
              </section>
            ) : (
              <>
                <div className="metrics">
                  {metrics.map(([name, n]) => (
                    <section key={name}>
                      <span>{name}</span>
                      <strong>{fmt(n)}</strong>
                    </section>
                  ))}
                </div>
                <details>
                  <summary>Compare original and cleaned row counts</summary>
                  <p>
                    Original: {fmt(active.processed)} rows. Clean:{" "}
                    {fmt(active.processed - active.duplicates - active.invalid)} rows. Excluded:{" "}
                    {fmt(active.invalid)} invalid and {fmt(active.duplicates)} duplicate rows.
                  </p>
                  <p>
                    Whitespace and category names are normalized. Missing payment methods and order
                    statuses become Unknown. The first valid transaction ID wins. The original
                    upload is retained. Choose clean in the quality filter before exporting accepted
                    rows.
                  </p>
                </details>
                <div className="row quality">
                  <b>Quality {last?.quality ?? "…"}%</b>
                  <span>Completeness {last?.completeness ?? "…"}%</span>
                  <span>Processed in {fmt(Number(active.seconds))} s</span>
                  <a href={"/api/" + base + "/report"} download="report.json">
                    Report ↓
                  </a>
                </div>
                <div className="row filters">
                  <input
                    placeholder="Search ID or product"
                    aria-label="Search records"
                    value={q}
                    onChange={(e) => {
                      search(e.target.value);
                      jump(1);
                    }}
                  />
                  <input
                    placeholder="Exact category"
                    aria-label="Category"
                    value={cat}
                    onChange={(e) => {
                      filter(e.target.value);
                      jump(1);
                    }}
                  />
                  <select
                    aria-label="Quality"
                    value={status}
                    onChange={(e) => {
                      include(e.target.value);
                      jump(1);
                    }}
                  >
                    {["all", "clean", "duplicate", "invalid"].map((x) => (
                      <option key={x} value={x}>
                        {x === "all" ? "All rows" : x}
                      </option>
                    ))}
                  </select>
                  <select
                    aria-label="Sort"
                    value={sort}
                    onChange={(e) => {
                      order(e.target.value);
                      jump(1);
                    }}
                  >
                    {["source", "amount", "recent"].map((x) => (
                      <option key={x}>{x}</option>
                    ))}
                  </select>
                  <button onClick={reset}>Clear</button>
                </div>
                {!result ? (
                  <p role="status">Loading analysis…</p>
                ) : (
                  <>
                    <div className="charts">
                      <section>
                        <h2>Monthly sales</h2>
                        <p>
                          Accepted amount · {fmt(result.stats.total ?? 0)} &nbsp; / &nbsp; Mean ·{" "}
                          {fmt(result.stats.mean ?? 0)}
                        </p>
                        <div aria-label="Sales by month">
                          {result.trend.length ? (
                            <ResponsiveContainer width="100%" height={215}>
                              <AreaChart data={result.trend}>
                                <CartesianGrid
                                  vertical={false}
                                  strokeDasharray="3 5"
                                  stroke="#72819d45"
                                />
                                <XAxis
                                  dataKey="month"
                                  {...axis}
                                  tickFormatter={(s) => String(s).slice(5)}
                                />
                                <YAxis
                                  {...axis}
                                  width={53}
                                  tickFormatter={(v) => (v >= 1000 ? v / 1000 + "k" : v)}
                                />
                                <Tooltip />
                                <Area
                                  dataKey="value"
                                  type="monotone"
                                  stroke="#3564d7"
                                  strokeWidth={3}
                                  fill="#3974eb25"
                                  isAnimationActive={false}
                                />
                              </AreaChart>
                            </ResponsiveContainer>
                          ) : (
                            <p>No accepted sales.</p>
                          )}
                        </div>
                      </section>
                      <section>
                        <h2>Category breakdown</h2>
                        <p>Top categories by row count</p>
                        <ResponsiveContainer width="100%" height={215}>
                          <BarChart data={result.categories} layout="vertical">
                            <XAxis type="number" {...axis} />
                            <YAxis type="category" dataKey="category" {...axis} width={63} />
                            <Tooltip />
                            <Bar
                              dataKey="n"
                              fill="#169d86"
                              radius={[0, 5, 5, 0]}
                              isAnimationActive={false}
                            />
                          </BarChart>
                        </ResponsiveContainer>
                      </section>
                    </div>
                    <section>
                      <header>
                        <h2>Transactions · {fmt(result.stats.n)}</h2>
                        <div className="row">
                          {["csv", "json"].map((x) => (
                            <a key={x} href={"/api/" + base + "/rows?" + params + "&export=" + x}>
                              Export {x.toUpperCase()} ↓
                            </a>
                          ))}
                        </div>
                      </header>
                      <div className="scroll">
                        <table>
                          <thead>
                            <tr>
                              {["ID", "Product", "Category", "Date", "Amount", "Validation"].map(
                                (x) => (
                                  <th key={x}>{x}</th>
                                ),
                              )}
                            </tr>
                          </thead>
                          <tbody>
                            {result.rows.map(({ seq, row_data: r, reason }) => (
                              <tr key={seq}>
                                {[
                                  "transaction_id",
                                  "product",
                                  "category",
                                  "transaction_date",
                                  "total_amount",
                                ].map((k) => (
                                  <td key={k}>{r[k] || "—"}</td>
                                ))}
                                <td className={reason ? "bad" : "good"}>{reason || "Accepted"}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                      {!result.rows.length && <p>No matching transactions.</p>}
                      <div className="row">
                        <button disabled={page === 1} onClick={() => jump(page - 1)}>
                          Previous
                        </button>
                        Page {page}
                        <button
                          disabled={page * 20 >= result.stats.n}
                          onClick={() => jump(page + 1)}
                        >
                          Next
                        </button>
                      </div>
                    </section>
                  </>
                )}
              </>
            )}
          </>
        )}
      </main>
    </div>
  );
}
createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
