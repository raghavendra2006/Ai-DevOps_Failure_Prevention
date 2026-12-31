import React, { useEffect, useState, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  Upload,
  Layers,
  Activity,
  ChartNoAxesCombined,
  ArrowUpRight,
  SlidersHorizontal,
  RotateCcw,
  Box,
  ChevronRight,
  GitCommitHorizontal,
  Files,
  UserRound,
  Workflow,
  Blocks,
  RefreshCcw,
  Cpu,
  MemoryStick,
  X,
  ArrowRight,
  ShieldCheck,
  TrendingUp,
  Download,
} from "lucide-react";
import "@fontsource-variable/inter/index.css";
import "./style.css";

const fields = {
  churn: ["Lines changed", GitCommitHorizontal],
  files: ["Files changed", Files],
  experience: ["Prior commits", UserRound],
  fail_rate: ["Build failures", Workflow, true],
  changes: ["IaC changes", Blocks],
  restarts: ["Pod restarts", RefreshCcw],
  cpu: ["CPU usage", Cpu, true],
  memory: ["Memory usage", MemoryStick, true],
  cpu_trend: ["CPU change", TrendingUp, true],
  memory_trend: ["Memory change", TrendingUp, true],
};
const pct = (x) => Number((x * 100).toFixed(1)) + "%";
const delta = (k) => k.endsWith("_trend");
const value = (k, v) =>
  delta(k)
    ? (v > 0 ? "+" : "") + Number((v * 100).toFixed(1)) + " pp"
    : fields[k]?.[2]
      ? pct(v)
      : v;
const tone = (action) => action.toLowerCase();
async function request(path, body) {
  const res = await fetch(
    "/api/" + path,
    body
      ? {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      }
      : {},
  );
  if (!res.ok) {
    const data = await res.json().catch(() => ({}));
    throw Error(
      Array.isArray(data.detail)
        ? data.detail
          .map((e) => e.loc.slice(1).join(" ") + " " + e.msg)
          .join(", ")
        : data.detail || "Request failed (" + res.status + ")",
    );
  }
  return res.json();
}

function Signals({ service, edit }) {
  return (
    <section>
      <header>
        <h2>Input signals</h2>
        <button className="link" onClick={edit}>
          Edit values <ArrowRight />
        </button>
      </header>
      <div className="signals">
        {Object.entries(fields).map(([k, [label, Icon]]) => (
          <div key={k}>
            <Icon />
            <strong>{value(k, service[k])}</strong>
            <span>{label}</span>
          </div>
        ))}
      </div>
      <p className="note">
        CPU and memory changes are measured in percentage points (pp) over 15
        minutes.
      </p>
    </section>
  );
}

function Explanation({ item }) {
  const rows = Object.entries(item.shap).sort(
    (a, b) => Math.abs(b[1]) - Math.abs(a[1]),
  );
  const max = Math.max(0.001, ...rows.map((r) => Math.abs(r[1])));
  return (
    <section>
      <header>
        <h2 className="name">{item.name}</h2>
        <span className={"pill " + tone(item.action)}>{item.action}</span>
      </header>
      <div className="details">
        <div className="split">
          <div>
            <small>Failure probability</small>
            <strong className={tone(item.action)}>{pct(item.risk)}</strong>
          </div>
          <div>
            <small title="Probability of the more likely binary class">
              {item.predicted_class} confidence
            </small>
            <strong>{pct(item.confidence)}</strong>
          </div>
        </div>
        <p className="note">Confidence is the more likely class score, not a validated uncertainty interval.</p>
        <p className="reason">
          <ShieldCheck />
          <span>{item.reason}</span>
        </p>
        <p className="guidance">
          <strong>
            {item.action === "Canary" ? "Canary release" : item.action}
          </strong>{" "}
          {item.guidance}
        </p>
        <h3>What influenced this prediction?</h3>
        <div className="legend">
          <span>Reduces risk</span>
          <span>Increases risk</span>
        </div>
        {rows.map(([key, v]) => (
          <div className="bar" key={key}>
            <span>{fields[key]?.[0] || key}</span>
            <div className="plot">
              <i
                style={{
                  [v >= 0 ? "left" : "right"]: "50%",
                  background: v >= 0 ? "var(--red)" : "var(--green)",
                  width: (Math.abs(v) / max) * 50 + "%",
                }}
              />
            </div>
            <b>
              {v > 0 ? "+" : ""}
              {v.toFixed(2)}
            </b>
          </div>
        ))}
        <p className="note">
          SHAP values in log odds. Add the contributions to the base value (
          {item.base.toFixed(2)}) and apply the sigmoid to recover failure
          probability.
        </p>
      </div>
    </section>
  );
}

function Editor({ service, save, close, busy, error }) {
  const ref = useRef(null);
  useEffect(() => {
    ref.current.showModal();
  }, []);
  function submit(e) {
    e.preventDefault();
    const edited = { name: service.name };
    for (const [k, v] of new FormData(e.currentTarget))
      edited[k] = fields[k][2] ? Number(v) / 100 : Number(v);
    save(edited);
  }
  return (
    <dialog
      ref={ref}
      onCancel={(e) => {
        e.preventDefault();
        if (!busy) close();
      }}
    >
      <header>
        <h2 className="name">Edit · {service.name}</h2>
        <button
          aria-label="Close"
          className="link"
          disabled={busy}
          onClick={close}
        >
          <X />
        </button>
      </header>
      <form onSubmit={submit}>
        <p>
          Use percentages for levels and signed percentage points (pp) for
          15-minute changes.
        </p>
        <div className="inputs">
          {Object.entries(fields).map(([k, [label, , ratio]]) => (
            <label key={k}>
              {label}
              {delta(k) ? " (pp)" : ratio ? " (%)" : ""}
              <input
                type="number"
                name={k}
                min={delta(k) ? -100 : 0}
                step={ratio ? "any" : 1}
                max={ratio ? 100 : undefined}
                required
                defaultValue={
                  ratio ? Number((service[k] * 100).toFixed(10)) : service[k]
                }
              />
            </label>
          ))}
        </div>
        {error && <p role="alert">{error}</p>}
        <button className="primary" disabled={busy}>
          {busy ? "Calculating…" : "Recalculate risk"} <ArrowRight />
        </button>
      </form>
    </dialog>
  );
}

function Evaluation() {
  const [rows, setRows] = useState([]),
    [error, setError] = useState(""),
    [summary, setSummary] = useState(null);
  useEffect(() => {
    Promise.all([request("metrics"), request("summary")])
      .then(([data, s]) => {
        setRows(data);
        setSummary(s);
      })
      .catch((e) => setError(e.message));
  }, []);
  const cols = ["precision", "recall", "f1", "auc"];
  return (
    <section>
      <header>
        <h2>Model comparison</h2>
        <small>Controlled fault injection</small>
      </header>
      {summary && (
        <p className="intro">
          Trained on {summary.training_rows} checks and tested on{" "}
          {summary.test_rows} later checks across {summary.test_releases}{" "}
          releases. XGBoost ranked a failing service first in{" "}
          <b>
            {summary.top_hits} of {summary.affected}
          </b>{" "}
          affected releases.
        </p>
      )}
      {error && <p role="alert">{error}</p>}
      <div style={{ overflowX: "auto" }}>
        <table>
          <thead>
            <tr>
              <th>Model</th>
              <th>Precision</th>
              <th>Recall</th>
              <th>F1</th>
              <th>ROC-AUC</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r, k) => (
              <tr key={r.model}>
                <td>
                  {r.model}
                  {k === 0
                    ? " · served"
                    : k < 4
                      ? " · fused"
                      : r.model === "Git only"
                        ? " · commits"
                        : ""}
                </td>
                {cols.map((k) => (
                  <td
                    key={k}
                    className={
                      r[k] === Math.max(...rows.map((m) => m[k])) ? "best" : ""
                    }
                  >
                    {r[k].toFixed(3)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="note">
        The first four models combine all six sources. Each remaining row uses
        XGBoost on one source. Green marks the column maximum. Classification
        cutoff is 50%. ROC-AUC compares ranking across thresholds.
      </p>
      {summary && (
        <>
          <header>
            <h2>Release policy</h2>
            <small>XGBoost</small>
          </header>
          <div style={{ overflowX: "auto" }}>
            <table>
              <thead>
                <tr>
                  <th>Action</th>
                  <th>Risk</th>
                  <th>Checks</th>
                  <th>Failures</th>
                </tr>
              </thead>
              <tbody>
                {[
                  ["Proceed", "Below 30%"],
                  ["Canary", "30% to under 70%"],
                  ["Rollback", "70% or above"],
                ].map(([a, threshold]) => (
                  <tr key={a}>
                    <td>
                      <span className={"pill " + tone(a)}>{a}</span>
                    </td>
                    <td>{threshold}</td>
                    <td>{summary.policy[a]?.candidates || 0}</td>
                    <td>{summary.policy[a]?.failures || 0}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="note">
            The testbed combines public commit statistics with simulated
            operations and injected readiness faults. Keep normal health checks
            for every action.
          </p>
        </>
      )}
    </section>
  );
}

function App() {
  const [evaluation, showEvaluation] = useState(false),
    [services, setServices] = useState([]),
    [results, setResults] = useState([]);
  const [selected, select] = useState(""),
    [editing, edit] = useState(false),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(true),
    [modified, setModified] = useState(false);
  const file = useRef(null);
  const [snapshot, setSnapshot] = useState(false);
  function saveSnapshot() {
    const url = URL.createObjectURL(
      new Blob([JSON.stringify({ services }, null, 2)], {
        type: "application/json",
      }),
    );
    const a = document.createElement("a");
    a.href = url;
    a.download = "release.json";
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  async function loadFile(e) {
    const input = e.target.files[0];
    e.target.value = "";
    if (!input) return;
    try {
      if (input.size > 512000) throw Error("Snapshot exceeds 500 KB.");
      const payload = JSON.parse(await input.text());
      if (!Array.isArray(payload?.services))
        throw Error("Expected a JSON object with a services array.");
      await run(null, payload);
    } catch (e) {
      setError(e.message);
    }
  }
  async function run(update, payload) {
    setBusy(true);
    setError("");
    try {
      const body = update
        ? {
          services: services.map((s) =>
            s.name === update.name ? update : s,
          ),
        }
        : payload || (await request("demo"));
      const { results } = await request("predict", body);
      if (!update) setSnapshot(!!payload);
      setServices(body.services);
      setResults(results);
      select(update?.name || results[0].name);
      setModified(!!update);
      edit(false);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  useEffect(() => {
    run();
  }, []);
  const service = services.find((s) => s.name === selected);
  return (
    <>
      <nav>
        <div className="container">
          <div className="logo">
            <Layers />
            ReleaseLens
          </div>
          <button
            aria-pressed={!evaluation}
            onClick={() => showEvaluation(false)}
          >
            <Activity />
            Risk overview
          </button>
          <button
            aria-pressed={evaluation}
            onClick={() => showEvaluation(true)}
          >
            <ChartNoAxesCombined />
            Evaluation
          </button>
          <a href="/docs" target="_blank" rel="noreferrer">
            API docs <ArrowUpRight />
          </a>
        </div>
      </nav>
      <main className="container">
        <div className="title">
          <div>
            <small>
              {evaluation
                ? "Model validation"
                : modified
                  ? "What-if scenario"
                  : snapshot
                    ? "Imported snapshot"
                    : "Demo release"}
            </small>
            <h1>{evaluation ? "Evaluation" : "Deployment risk"}</h1>
          </div>
          {!evaluation && (
            <div className="actions">
              <input
                hidden
                style={{ display: "none" }}
                type="file"
                ref={file}
                accept=".json,application/json"
                onChange={loadFile}
              />
              <button disabled={busy} onClick={() => file.current.click()}>
                <Upload />
                Load JSON
              </button>
              <button disabled={busy || !service} onClick={saveSnapshot}>
                <Download />
                Save JSON
              </button>
              <button disabled={busy} onClick={() => run()}>
                <RotateCcw />
                Reset demo
              </button>
              <button
                className="primary"
                disabled={!service || busy}
                onClick={() => edit(true)}
              >
                <SlidersHorizontal />
                Edit signals
              </button>
            </div>
          )}
        </div>
        {evaluation ? (
          <Evaluation />
        ) : (
          <>
            {error && !editing && <p role="alert">{error}</p>}
            {busy && !service && <p>Analyzing demo release…</p>}
            {service && (
              <div className="layout">
                <div className="left">
                  <section>
                    <header>
                      <h2>Service ranking</h2>
                      <small>Highest risk first</small>
                    </header>
                    <p className="note">Research estimates only. Proceed does not guarantee readiness; keep independent health checks.</p>
                    {results.map((r) => (
                      <button
                        className="row"
                        key={r.name}
                        aria-pressed={selected === r.name}
                        onClick={() => select(r.name)}
                      >
                        <Box />
                        <span className="name">{r.name}</span>
                        <span className={"track " + tone(r.action)}>
                          <i style={{ width: pct(r.risk) }} />
                        </span>
                        <b>{pct(r.risk)}</b>
                        <span className={"pill " + tone(r.action)}>
                          {r.action}
                        </span>
                        <ChevronRight />
                      </button>
                    ))}
                  </section>
                  <Signals service={service} edit={() => edit(true)} />
                </div>
                <Explanation item={results.find((r) => r.name === selected)} />
                {editing && (
                  <Editor
                    service={service}
                    save={run}
                    close={() => {
                      edit(false);
                      setError("");
                    }}
                    error={error}
                    busy={busy}
                  />
                )}
              </div>
            )}
            <footer>
              Research demo trained on injected faults. Recommendations never
              change a deployment.
            </footer>
          </>
        )}
      </main>
    </>
  );
}
createRoot(document.getElementById("root")).render(<App />);
