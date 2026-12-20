import React from "react";
import { Brain, GitBranch, Radar, Truck } from "lucide-react";

export default function ExplainabilityTab({ state }) {
  const xai = state?.xai || {};
  const monitorTraces = xai.monitor_traces || [];
  const priorityTraces = xai.priority_traces || [];
  const resourceTraces = xai.resource_traces || [];
  const breakdowns = xai.utility_breakdowns || [];

  return (
    <div className="section-stack">
      {/* Agent 2 Utility Score Breakdown */}
      <div className="card">
        <div className="card-header">
          <h2>
            <Brain size={18} color="#0f4c81" /> Agent 2 — Utility Score Breakdown (White-Box XAI)
          </h2>
        </div>
        <div className="formula-box">
          Utility (0–100) = 0.35 × Severity + 0.30 × Affected_Population + 0.20 ×
          Vulnerable_Urgency + 0.15 × Access_Isolation &nbsp;|&nbsp; P1 ≥ 72 &bull;
          P2 ≥ 45 &bull; P3 &lt; 45
        </div>

        {breakdowns.length === 0 ? (
          <div className="empty-state">
            No active utility assessments yet. Advance the simulation to generate
            explainable scores.
          </div>
        ) : (
          <>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Zone</th>
                    <th>Disaster</th>
                    <th>Severity (35%)</th>
                    <th>Population (30%)</th>
                    <th>Vuln/Urg (20%)</th>
                    <th>Isolation (15%)</th>
                    <th>Total</th>
                    <th>Tier</th>
                    <th style={{ minWidth: 160 }}>Contribution</th>
                  </tr>
                </thead>
                <tbody>
                  {breakdowns.map((b) => (
                    <tr key={b.zone_id}>
                      <td><strong>{b.zone_name}</strong></td>
                      <td>{b.disaster_type}</td>
                      <td>{b.severity_weighted.toFixed(2)}</td>
                      <td>{b.population_weighted.toFixed(2)}</td>
                      <td>{b.vulnerability_weighted.toFixed(2)}</td>
                      <td>{b.isolation_weighted.toFixed(2)}</td>
                      <td><strong>{b.total_utility.toFixed(2)}</strong></td>
                      <td>
                        <span
                          className={`badge ${
                            b.priority_tier.startsWith("P1")
                              ? "badge-P1"
                              : b.priority_tier.startsWith("P2")
                              ? "badge-P2"
                              : "badge-P3"
                          }`}
                        >
                          {b.priority_tier}
                        </span>
                      </td>
                      <td>
                        <div className="utility-bar" title={b.explanation}>
                          <div className="seg-sev" style={{ width: `${b.severity_weighted}%` }} />
                          <div className="seg-pop" style={{ width: `${b.population_weighted}%` }} />
                          <div className="seg-vul" style={{ width: `${b.vulnerability_weighted}%` }} />
                          <div className="seg-iso" style={{ width: `${b.isolation_weighted}%` }} />
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="legend">
              <span><i className="dot seg-sev" /> Severity (35%)</span>
              <span><i className="dot seg-pop" /> Affected Population (30%)</span>
              <span><i className="dot seg-vul" /> Vulnerability / Rapid Onset (20%)</span>
              <span><i className="dot seg-iso" /> Isolation / Road Blockage (15%)</span>
            </div>
          </>
        )}
      </div>

      {/* Agent 1 & Agent 3 Reasoning Traces */}
      <div className="two-col">
        <div className="card">
          <div className="card-header">
            <h3>
              <Radar size={17} color="#0f766e" /> Agent 1 — Symbolic IF-THEN Rules Fired
            </h3>
          </div>
          {monitorTraces.length === 0 ? (
            <div className="empty-state">No rules fired yet.</div>
          ) : (
            monitorTraces.slice(0, 14).map((t, idx) => (
              <div key={idx} className="trace-item">
                <div className="trace-meta">Tick {t.tick} &bull; {t.trace_type}</div>
                <div>{t.summary}</div>
              </div>
            ))
          )}
        </div>

        <div className="card">
          <div className="card-header">
            <h3>
              <Truck size={17} color="#6d28d9" /> Agent 3 — Allocation &amp; Negotiation Log
            </h3>
          </div>
          {resourceTraces.length === 0 ? (
            <div className="empty-state">No dispatch or negotiation decisions yet.</div>
          ) : (
            resourceTraces.slice(0, 14).map((t, idx) => {
              const cls = t.details?.is_reallocation
                ? "realloc"
                : t.details?.decision === "REFUSE"
                ? "refuse"
                : "";
              return (
                <div key={idx} className={`trace-item ${cls}`}>
                  <div className="trace-meta">Tick {t.tick} &bull; {t.trace_type}</div>
                  <div>{t.summary}</div>
                </div>
              );
            })
          )}
        </div>
      </div>

      {/* Comparative Ranking Trace */}
      <div className="card">
        <div className="card-header">
          <h3>Agent 2 — Comparative Priority Reasoning Trace</h3>
        </div>
        {priorityTraces.length === 0 ? (
          <div className="empty-state">No prioritization explanations recorded yet.</div>
        ) : (
          priorityTraces.slice(0, 12).map((t, idx) => (
            <div key={idx} className="trace-item">
              <div className="trace-meta">Tick {t.tick} &bull; {t.zone_id || "ALL"}</div>
              <div>{t.summary}</div>
              {t.details?.explanation && (
                <div style={{ fontSize: "0.77rem", color: "#475569", marginTop: 4 }}>
                  {t.details.explanation}
                </div>
              )}
            </div>
          ))
        )}
      </div>
    </div>
  );
}
