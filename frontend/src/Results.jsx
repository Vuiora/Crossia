import React from "react";

export function formattedDate(value) {
  const date = new Date(value);
  if (!Number.isFinite(date.getTime())) return String(value || "—");
  return new Intl.DateTimeFormat("zh-CN", {
    year: "numeric", month: "2-digit", day: "2-digit",
    hour: "2-digit", minute: "2-digit", hour12: false
  }).format(date);
}

function number(value) {
  return Number.isFinite(value)
    ? value.toLocaleString("zh-CN", { maximumSignificantDigits: 6 })
    : "—";
}

export function Status({ supported }) {
  return <span className={"status " + (supported ? "pass" : "neutral")}>
    <i aria-hidden="true" />{supported ? "实验支持" : "未获支持"}
  </span>;
}

export function Results({ run, title, resultRef }) {
  const r = run.result;
  return <article className="panel results" ref={resultRef} tabIndex="-1" aria-label="实验结果">
    <header className="section-head">
      <div><span className="subhead">实验结果</span><h2>{title}</h2></div>
      <Status supported={r.supported} />
    </header>
    <div className="run-meta">
      <span>{formattedDate(run.created_at)}</span>
      <span>种子 <code>{run.seed}</code></span>
      <span>{run.scheduler === "gpt" ? "GPT 调度" : "本地策略"}</span>
      {run.scheduler_model && <span>{run.scheduler_model}</span>}
    </div>
    {run.scheduler_note && <p className="muted">{run.scheduler_note}</p>}
    <section className="result-block"><h3>候选假设</h3><p>{r.hypothesis}</p></section>
    <section className="result-block">
      <h3>结构映射</h3>
      <ul className="mappings">{r.mapping.map((m, i) =>
        <li key={i}><span>{m.source}</span><b aria-label="映射到">→</b><span>{m.target}</span></li>)}</ul>
    </section>
    <section className="result-block">
      <h3>对照实验</h3>
      <p className="muted">{r.metric} · {r.direction === "lower" ? "越低越好" : "越高越好"} · {r.trials} 次配对试验</p>
      <div className="metrics">
        <div><span>基线策略</span><strong>{number(r.baseline)}</strong><small>{r.unit}</small></div>
        <div><span>迁移策略</span><strong>{number(r.candidate)}</strong><small>{r.unit}</small></div>
      </div>
      <p>{r.method}</p>
      {r.decision_rule && <p><strong>支持判据</strong>　{r.decision_rule}</p>}
      {Number.isFinite(r.p_value) && <p className="muted">候选策略在 {r.trials} 组配对中胜出 {r.wins} 组，单侧符号检验 p = {number(r.p_value)}。</p>}
    </section>
    <section className="result-block"><h3>映射审查</h3><p>{r.critique}</p></section>
    <section className="result-block"><h3>适用条件与局限</h3><p>{r.limitations}</p></section>
    {r.samples?.length > 0 && <details><summary>查看配对样本（{r.samples.length}）</summary>
      <div className="data-scroll"><table><caption className="sr-only">配对试验，单位为 {r.unit}</caption>
        <thead><tr><th scope="col">试验</th><th scope="col">基线策略</th><th scope="col">迁移策略</th></tr></thead>
        <tbody>{r.samples.map((s, i) => <tr key={i}><th scope="row">{i + 1}</th><td>{number(s.baseline)}</td><td>{number(s.candidate)}</td></tr>)}</tbody>
      </table></div></details>}
    {r.code && <details><summary>查看复现实验代码 · Python</summary>
      {r.runtime && <p className="muted">原始运行环境　{r.runtime}</p>}
      <pre tabIndex="0"><code>{r.code}</code></pre></details>}
  </article>;
}
