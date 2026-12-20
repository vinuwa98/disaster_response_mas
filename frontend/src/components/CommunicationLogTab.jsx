import React, { useMemo, useState } from "react";
import {
  ArrowRightLeft,
  Brain,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Info,
  MessageSquare,
  Radar,
  Send,
  Truck,
  XCircle,
} from "lucide-react";

function AgentBadgeIcon({ name }) {
  if (name === "HazardMonitorAgent") return <Radar size={13} color="#0f766e" />;
  if (name === "PriorityAssessmentAgent") return <Brain size={13} color="#b45309" />;
  return <Truck size={13} color="#6d28d9" />;
}

function PerfIcon({ performative }) {
  if (performative === "INFORM") return <Info size={12} />;
  if (performative === "CFP") return <Send size={12} />;
  if (performative === "PROPOSE") return <ArrowRightLeft size={12} />;
  if (performative === "ACCEPT-PROPOSAL") return <CheckCircle2 size={12} />;
  if (performative === "REFUSE" || performative === "REJECT-PROPOSAL") {
    return <XCircle size={12} />;
  }
  return null;
}

const AGENTS = [
  "ALL",
  "HazardMonitorAgent",
  "PriorityAssessmentAgent",
  "ResourceCoordinatorAgent",
];

const PERFORMATIVES = [
  "ALL",
  "INFORM",
  "CFP",
  "PROPOSE",
  "ACCEPT-PROPOSAL",
  "REJECT-PROPOSAL",
  "REFUSE",
];

function summarizeMessage(msg) {
  const c = msg.content || {};
  if (msg.performative === "INFORM" && c.alert) {
    return `${c.alert.zone_name}: ${c.alert.disaster_type} (${c.alert.severity})`;
  }
  if (msg.performative === "INFORM" && c.type === "DISPATCH_CONFIRMED") {
    return `Confirmed dispatch to ${c.zone_name}: ${(c.dispatched_units || []).join(", ")} (ETA ${c.eta_min}m)`;
  }
  if (msg.performative === "CFP") {
    return `Request for ${c.zone_name} (${c.priority_tier}) — ${(c.required_resources || []).join(", ")}`;
  }
  if (msg.performative === "PROPOSE" && c.plan) {
    return `${c.plan.is_reallocation ? "[REALLOCATION] " : ""}${c.plan.zone_name}: ${(c.plan.proposed_unit_ids || []).join(", ")} (ETA ${c.plan.eta_min}m)`;
  }
  if (msg.performative === "ACCEPT-PROPOSAL") {
    return `Accepted ${(c.accepted_unit_ids || []).join(", ")} for ${c.zone_name}`;
  }
  if (msg.performative === "REJECT-PROPOSAL") {
    return `Rejected proposal for ${c.zone_name}: ${c.reason}`;
  }
  if (msg.performative === "REFUSE") {
    return `Refused ${c.zone_name} — ${c.reason}`;
  }
  return c.type || "ACL Message";
}

export default function CommunicationLogTab({ state }) {
  const [agentFilter, setAgentFilter] = useState("ALL");
  const [perfFilter, setPerfFilter] = useState("ALL");
  const [expanded, setExpanded] = useState({});

  const filtered = useMemo(() => {
    const all = state?.acl_messages || [];
    return all.filter((m) => {
      const okAgent =
        agentFilter === "ALL" ||
        m.sender === agentFilter ||
        m.receiver === agentFilter;
      const okPerf =
        perfFilter === "ALL" || m.performative === perfFilter;
      return okAgent && okPerf;
    });
  }, [state?.acl_messages, agentFilter, perfFilter]);

  const toggle = (id) => {
    setExpanded((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  return (
    <div className="card">
      <div className="card-header">
        <h2>
          <MessageSquare size={18} color="#6d28d9" /> FIPA-ACL Agent Communication Log ({filtered.length})
        </h2>
        <div className="filters">
          <select
            value={agentFilter}
            onChange={(e) => setAgentFilter(e.target.value)}
          >
            {AGENTS.map((a) => (
              <option key={a} value={a}>
                Agent: {a}
              </option>
            ))}
          </select>
          <select
            value={perfFilter}
            onChange={(e) => setPerfFilter(e.target.value)}
          >
            {PERFORMATIVES.map((p) => (
              <option key={p} value={p}>
                Performative: {p}
              </option>
            ))}
          </select>
        </div>
      </div>

      {filtered.length === 0 ? (
        <div className="empty-state">
          No FIPA-ACL messages match the current filters. Run a simulation tick to
          observe agent communication and Contract Net negotiation.
        </div>
      ) : (
        <div>
          {filtered.map((msg) => {
            const isOpen = !!expanded[msg.message_id];
            return (
              <div key={msg.message_id} className="msg-card">
                <div
                  className="msg-summary"
                  onClick={() => toggle(msg.message_id)}
                >
                  {isOpen ? <ChevronDown size={15} /> : <ChevronRight size={15} />}
                  <span className="badge badge-neutral">
                    {msg.message_id} &bull; T{msg.tick}
                  </span>
                  <span className={`badge badge-${msg.performative}`}>
                    <PerfIcon performative={msg.performative} />
                    {msg.performative}
                  </span>
                  <span className="inline-icon" style={{ fontSize: "0.8rem", fontWeight: 600 }}>
                    <AgentBadgeIcon name={msg.sender} />
                    {msg.sender} &rarr;
                    <AgentBadgeIcon name={msg.receiver} />
                    {msg.receiver}
                  </span>
                  <span style={{ fontSize: "0.82rem", color: "#475569", flex: 1 }}>
                    {summarizeMessage(msg)}
                  </span>
                </div>
                {isOpen && (
                  <pre className="msg-payload">
                    {JSON.stringify(msg, null, 2)}
                  </pre>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
