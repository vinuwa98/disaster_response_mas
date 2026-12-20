import React from "react";
import {
  Activity,
  AlertTriangle,
  Gauge,
  MessageSquare,
  Truck,
} from "lucide-react";

export default function KpiRow({ kpis, autoLive }) {
  if (!kpis) return null;

  return (
    <div className="kpi-grid">
      <div className={`kpi-card ${autoLive ? "kpi-live" : ""}`}>
        <div className="kpi-label">
          <Activity size={15} color="#0284c7" /> Active Emergencies
        </div>
        <div className="kpi-value">{kpis.active_emergencies}</div>
        <div className="kpi-sub">Response Rate: {kpis.response_rate_pct}%</div>
      </div>

      <div className="kpi-card">
        <div className="kpi-label">
          <AlertTriangle size={15} color="#b91c1c" /> Critical (P1) Zones
        </div>
        <div
          className="kpi-value"
          style={{ color: kpis.p1_count > 0 ? "#b91c1c" : undefined }}
        >
          {kpis.p1_count}
        </div>
        <div className="kpi-sub">P1 Coverage: {kpis.p1_coverage_pct}%</div>
      </div>

      <div className="kpi-card">
        <div className="kpi-label">
          <Truck size={15} color="#0f766e" /> Resources Avail / Dep
        </div>
        <div className="kpi-value">
          {kpis.available_resources} / {kpis.deployed_resources}
        </div>
        <div className="kpi-sub">
          Utilization: {kpis.resource_utilization_pct}% ({kpis.total_resources} total)
        </div>
      </div>

      <div className="kpi-card">
        <div className="kpi-label">
          <MessageSquare size={15} color="#6d28d9" /> ACL Messages Sent
        </div>
        <div className="kpi-value">{kpis.total_acl_messages}</div>
        <div className="kpi-sub">Ontology: disaster-response-v1</div>
      </div>

      <div className="kpi-card">
        <div className="kpi-label">
          <Gauge size={15} color="#15803d" /> Performance Score
        </div>
        <div className="kpi-value" style={{ color: "#15803d" }}>
          {kpis.overall_performance_score}%
        </div>
        <div className="kpi-sub">
          Utility Addressed: {kpis.avg_utility_addressed}%
        </div>
      </div>
    </div>
  );
}
