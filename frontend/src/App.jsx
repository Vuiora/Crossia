import React, { useEffect, useRef, useState } from "react";
import { Field } from "./Field";
import { Results, Status, formattedDate } from "./Results";

const pages = {
  workbench: { name: "聚变工作台", icon: "grid", intro: "选择源理论与目标问题，运行一次可复现的跨学科实验。" },
  history: { name: "实验记录", icon: "list", intro: "回看每次实验的假设、配对结果与验证条件。" },
  library: { name: "知识目录", icon: "book", intro: "浏览可参与实验的源理论与目标问题。" }
};

function pageFromHash() {
  const hash = window.location.hash.slice(1);
  return Object.hasOwn(pages, hash) ? hash : "workbench";
}

async function api(path, options) {
  const response = await fetch(path, options);
  if (!response.ok) {
    const data = await response.json().catch(() => null);
    const detail = Array.isArray(data?.detail)
      ? data.detail.map(item => item.msg).join("，") : data?.detail;
    throw new Error(typeof detail === "string" ? detail : "服务请求失败（" + response.status + "）");
  }
  return response.json();
}

function sourceName(catalog, id) {
  return catalog?.theories.find(item => item.id === id)?.name || id;
}

function targetName(catalog, id) {
  return catalog?.problems.find(item => item.id === id)?.name || id;
}

function titleOf(run, catalog) {
  return sourceName(catalog, run.theory_id) + " → " + targetName(catalog, run.problem_id);
}

function targetsFor(catalog, theoryId) {
  if (!catalog) return [];
  if (!catalog.pairs) return catalog.problems;
  return catalog.problems.filter(p => catalog.pairs.some(pair =>
    pair.theory_id === theoryId && pair.problem_id === p.id));
}

function Sidebar({ page }) {
  return <aside className="sidebar">
    <a className="brand" href="#workbench" aria-label="Crossia 聚变工作台">
      <span className="brand-mark" aria-hidden="true"><i /><i /></span>
      <span>Crossia<span className="brand-point">.</span></span>
    </a>
    <div className="brand-desc">跨学科知识聚变引擎</div>
    <nav aria-label="主导航">{Object.entries(pages).map(([key, item]) =>
      <a key={key} href={"#" + key} aria-current={page === key ? "page" : undefined}>
        <i className={"nav-icon icon-" + item.icon} aria-hidden="true" />{item.name}
      </a>)}</nav>
  </aside>;
}

function Workbench({ catalog, busy, onRun }) {
  const allowedSources = catalog.theories.filter(t => targetsFor(catalog, t.id).length);
  const first = allowedSources[0]?.id || "";
  const [theoryId, setTheoryId] = useState(first);
  const [problemId, setProblemId] = useState(targetsFor(catalog, first)[0]?.id || "");
  const [mode, setMode] = useState("directed");
  const [seed, setSeed] = useState("");
  const isRandom = mode === "random";
  const targets = targetsFor(catalog, theoryId);
  const theory = catalog.theories.find(t => t.id === theoryId);
  const problem = catalog.problems.find(p => p.id === problemId);

  function changeTheory(id) {
    setTheoryId(id);
    const next = targetsFor(catalog, id);
    if (!next.some(p => p.id === problemId)) setProblemId(next[0]?.id || "");
  }

  function submit(event) {
    event.preventDefault();
    const request = { mode };
    if (!isRandom) Object.assign(request, { theory_id: theoryId, problem_id: problemId });
    if (seed !== "") request.seed = Number(seed);
    onRun(request);
  }

  return <>
    <div className="preview">
      <div className="preview-copy">
        <span className="preview-label"><i aria-hidden="true" />{isRandom ? "随机聚变" : "当前探索组合"}</span>
        {isRandom ? <h2>随机探索学科组合</h2> : <h2>{theory?.name || "选择源理论"} <em>→</em> {problem?.name || "选择目标问题"}</h2>}
        <p>{isRandom ? "由调度器在可运行的理论与问题组合中选择。" : [theory?.discipline, problem?.discipline].filter(Boolean).join("　×　")}</p>
      </div>
      <Field />
    </div>
    <form className="panel config" onSubmit={submit} aria-busy={busy}>
      <div className="section-head">
        <h2>实验配置</h2>
        <div className="toggle" role="group" aria-label="探索模式">
          {Object.entries({ directed: "定向聚变", random: "随机聚变" }).map(([value, label]) =>
            <button type="button" aria-pressed={mode === value} disabled={busy} key={value} onClick={() => setMode(value)}>{label}</button>)}
        </div>
      </div>
      {!isRandom && <div className="picker-grid">
        <div className="picker">
          <label htmlFor="source">源理论</label>
          <select id="source" value={theoryId} onChange={e => changeTheory(e.target.value)} required disabled={busy}>
            {allowedSources.map(t => <option key={t.id} value={t.id}>{t.name}</option>)}
          </select>
          <p>{theory?.description}</p>
        </div>
        <div className="picker">
          <label htmlFor="target">目标问题</label>
          <select id="target" value={problemId} onChange={e => setProblemId(e.target.value)} required disabled={busy}>
            {targets.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select>
          <p>{problem?.description}</p>
        </div>
      </div>}
      <div className="run-controls">
        <div className="seed-control">
          <label htmlFor="seed">随机种子</label>
          <input id="seed" type="number" step="1" min="0" max="4294967295" placeholder="自动生成"
            value={seed} onChange={e => setSeed(e.target.value)} disabled={busy} />
        </div>
        <button className="primary" type="submit" disabled={busy || !allowedSources.length}>
          {busy ? <><i className="spinner" />正在运行实验</> : <>运行聚变实验<span aria-hidden="true">↗</span></>}
        </button>
      </div>
    </form>
  </>;
}

function RunList({ runs, catalog, openRun, selectedId, busy, compact }) {
  return <section className="panel run-list">
    <header className="section-head"><h2>{compact ? "最近实验" : "全部实验"} <small>{runs.length}</small></h2>
      {compact && runs.length > 3 && <a className="text-action" href="#history">查看全部 →</a>}
    </header>
    {runs.length ? <ul>{(compact ? runs.slice(0, 3) : runs).map(run =>
      <li key={run.id}>
        <button className={"run-row" + (selectedId === run.id ? " selected" : "")}
          type="button" onClick={() => openRun(run.id)} disabled={busy}>
          <span className="row-marker" aria-hidden="true">↗</span>
          <span className="row-name"><strong>{titleOf(run, catalog)}</strong><small>{formattedDate(run.created_at)} · 种子 {run.seed}</small></span>
          {run.result && <Status supported={run.result.supported} />}<b className="arrow" aria-hidden="true">›</b>
        </button>
      </li>)}</ul> : <div className="empty">
        <span className="empty-icon icon-list nav-icon" aria-hidden="true" />
        <div><strong>暂无实验记录</strong><p>完成一次聚变实验后，可在这里查看结果。</p></div>
      </div>}
  </section>;
}

function Library({ catalog }) {
  return <div className="library-grid">{[
    ["源理论", catalog.theories], ["目标问题", catalog.problems]
  ].map(([title, items]) => <section className="panel" key={title}>
    <header className="section-head"><h2>{title} <small>{items.length}</small></h2></header>
    <ul className="library-items">{items.map(item => <li key={item.id}>
      <span className="discipline">{item.discipline}</span><h3>{item.name}</h3><p>{item.description}</p>
    </li>)}</ul>
  </section>)}</div>;
}

export default function App() {
  const [page, setPage] = useState(pageFromHash);
  const [catalog, setCatalog] = useState(null);
  const [runs, setRuns] = useState([]);
  const [active, setActive] = useState(null);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [retry, setRetry] = useState(0);
  const requestLock = useRef(false);
  const resultRef = useRef(null);
  const focusResult = useRef(false);

  useEffect(() => {
    const change = () => setPage(pageFromHash());
    window.addEventListener("hashchange", change);
    return () => window.removeEventListener("hashchange", change);
  }, []);
  useEffect(() => {
    const controller = new AbortController();
    const options = { signal: controller.signal };
    setLoading(true);
    setError("");
    Promise.all([api("/api/catalog", options), api("/api/runs", options)])
      .then(([catalogData, history]) => { setCatalog(catalogData); setRuns(history.runs); })
      .catch(e => { if (!controller.signal.aborted) setError(e.message); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [retry]);
  useEffect(() => {
    if (active && focusResult.current && resultRef.current) {
      resultRef.current.focus({ preventScroll: true });
      resultRef.current.scrollIntoView({ block: "start" });
      focusResult.current = false;
    }
  }, [active, page]);

  async function loadOrRun(id, payload) {
    if (requestLock.current) return;
    requestLock.current = true;
    setBusy(true);
    setError("");
    try {
      const record = payload
        ? await api("/api/runs", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) })
        : await api("/api/runs/" + encodeURIComponent(id));
      if (payload) setRuns(list => [record, ...list.filter(r => r.id !== record.id)]);
      focusResult.current = true;
      setActive(record);
    } catch (e) {
      setError(e.message);
    } finally {
      requestLock.current = false;
      setBusy(false);
    }
  }

  const list = <RunList runs={runs} catalog={catalog} openRun={id => loadOrRun(id)}
    selectedId={active?.id} busy={busy} compact={page === "workbench"} />;
  const results = active && <Results run={active} title={titleOf(active, catalog)} resultRef={resultRef} />;

  return <div className="shell">
    <a className="skip" href="#main" onClick={event => {
      event.preventDefault();
      document.getElementById("main")?.focus();
    }}>跳到主要内容</a>
    <Sidebar page={page} />
    <main id="main" tabIndex="-1">
      <div className="topbar"><span>研究空间 <i aria-hidden="true">/</i> <b>{pages[page].name}</b></span>
        <span className="connection"><i aria-hidden="true" className={catalog ? "ready" : ""} />
          {catalog ? (catalog.scheduler === "gpt" ? "GPT 调度" : "本地调度") : (loading ? "连接中" : "未连接")}</span>
      </div>
      <div className="content">
        <header className="page-head"><h1>{pages[page].name}</h1><p>{pages[page].intro}</p></header>
        {error && <div className="error" role="alert"><span>{error}</span>{!catalog && <button type="button" onClick={() => setRetry(x => x + 1)}>重新连接</button>}</div>}
        {loading && <p role="status" className="loading">正在读取实验目录和记录…</p>}
        {catalog && page === "workbench" && <>
          <Workbench catalog={catalog} busy={busy} onRun={payload => loadOrRun(null, payload)} />
          {results}{list}
        </>}
        {catalog && page === "history" && <>{list}{results}</>}
        {catalog && page === "library" && <Library catalog={catalog} />}
      </div>
    </main>
  </div>;
}
