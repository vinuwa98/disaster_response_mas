import React from "react";
import { Database, Layers, Network } from "lucide-react";

export default function ArchitecturePeasTab({ state }) {
  const peas = state?.peas_summary?.peas || [];
  const props = state?.peas_summary?.environment_properties || [];
  const tables = state?.peas_summary?.database_tables || [];

  return (
    <div className="section-stack">
      <div className="card">
        <div className="card-header">
          <h2>
            <Network size={18} color="#0f4c81" /> Multi-Agent Interaction &amp; Contract Net Flow
          </h2>
          <span className="badge badge-INFORM">
            Ontology: {state?.peas_summary?.ontology || "disaster-response-ontology-v1"}
          </span>
        </div>

        <div style={{ overflowX: "auto" }}>
          <svg
            viewBox="0 0 920 230"
            width="100%"
            style={{ maxWidth: 920, display: "block", margin: "0 auto" }}
          >
            <defs>
              <marker
                id="arrowBlue"
                markerWidth="10"
                markerHeight="7"
                refX="9"
                refY="3.5"
                orient="auto"
              >
                <polygon points="0 0, 10 3.5, 0 7" fill="#0f4c81" />
              </marker>
              <marker
                id="arrowPurple"
                markerWidth="10"
                markerHeight="7"
                refX="9"
                refY="3.5"
                orient="auto"
              >
                <polygon points="0 0, 10 3.5, 0 7" fill="#6d28d9" />
              </marker>
              <marker
                id="arrowTeal"
                markerWidth="10"
                markerHeight="7"
                refX="9"
                refY="3.5"
                orient="auto"
              >
                <polygon points="0 0, 10 3.5, 0 7" fill="#0f766e" />
              </marker>
            </defs>

            {/* Environment */}
            <rect x="20" y="65" width="160" height="100" rx="10" fill="#e0f2fe" stroke="#0284c7" strokeWidth="2" />
            <text x="100" y="98" textAnchor="middle" fontWeight="700" fontSize="13" fill="#0f172a">
              DisasterEnvironment
            </text>
            <text x="100" y="118" textAnchor="middle" fontSize="11" fill="#334155">
              5 Sri Lankan Districts
            </text>
            <text x="100" y="136" textAnchor="middle" fontSize="11" fill="#475569">
              (PEAS Task Env)
            </text>

            {/* Agent 1 */}
            <rect x="240" y="55" width="180" height="115" rx="10" fill="#ccfbf1" stroke="#0f766e" strokeWidth="2" />
            <text x="330" y="85" textAnchor="middle" fontWeight="700" fontSize="13" fill="#0f172a">
              Agent 1
            </text>
            <text x="330" y="103" textAnchor="middle" fontWeight="700" fontSize="12" fill="#0f766e">
              HazardMonitorAgent
            </text>
            <text x="330" y="123" textAnchor="middle" fontSize="11" fill="#334155">
              Model-Based Reflex
            </text>
            <text x="330" y="140" textAnchor="middle" fontSize="11" fill="#475569">
              Symbolic IF-THEN Rules
            </text>

            {/* Agent 2 */}
            <rect x="490" y="55" width="185" height="115" rx="10" fill="#fef3c7" stroke="#d97706" strokeWidth="2" />
            <text x="582" y="85" textAnchor="middle" fontWeight="700" fontSize="13" fill="#0f172a">
              Agent 2
            </text>
            <text x="582" y="103" textAnchor="middle" fontWeight="700" fontSize="12" fill="#b45309">
              PriorityAssessmentAgent
            </text>
            <text x="582" y="123" textAnchor="middle" fontSize="11" fill="#334155">
              Utility-Based + XAI
            </text>
            <text x="582" y="140" textAnchor="middle" fontSize="11" fill="#475569">
              CNP Initiator (35/30/20/15)
            </text>

            {/* Agent 3 */}
            <rect x="735" y="55" width="170" height="115" rx="10" fill="#ede9fe" stroke="#6d28d9" strokeWidth="2" />
            <text x="820" y="85" textAnchor="middle" fontWeight="700" fontSize="13" fill="#0f172a">
              Agent 3
            </text>
            <text x="820" y="103" textAnchor="middle" fontWeight="700" fontSize="11.5" fill="#6d28d9">
              ResourceCoordinator
            </text>
            <text x="820" y="123" textAnchor="middle" fontSize="11" fill="#334155">
              Goal-Based Planning
            </text>
            <text x="820" y="140" textAnchor="middle" fontSize="11" fill="#475569">
              Reallocation &amp; Standby
            </text>

            {/* Arrows */}
            <line x1="180" y1="112" x2="238" y2="112" stroke="#0f766e" strokeWidth="2" markerEnd="url(#arrowTeal)" />
            <text x="209" y="104" textAnchor="middle" fontSize="10" fill="#0f766e" fontWeight="700">Sensors</text>

            <line x1="420" y1="108" x2="488" y2="108" stroke="#0f4c81" strokeWidth="2" markerEnd="url(#arrowBlue)" />
            <text x="454" y="100" textAnchor="middle" fontSize="10" fill="#0f4c81" fontWeight="700">INFORM</text>

            <line x1="675" y1="84" x2="733" y2="84" stroke="#0f4c81" strokeWidth="2" markerEnd="url(#arrowBlue)" />
            <text x="704" y="76" textAnchor="middle" fontSize="10" fill="#0f4c81" fontWeight="700">CFP</text>

            <line x1="733" y1="110" x2="677" y2="110" stroke="#6d28d9" strokeWidth="2" markerEnd="url(#arrowPurple)" />
            <text x="704" y="103" textAnchor="middle" fontSize="9.5" fill="#6d28d9" fontWeight="700">PROPOSE/REFUSE</text>

            <line x1="675" y1="138" x2="733" y2="138" stroke="#0f766e" strokeWidth="2" markerEnd="url(#arrowTeal)" />
            <text x="704" y="153" textAnchor="middle" fontSize="9.5" fill="#0f766e" fontWeight="700">ACCEPT/REJECT</text>

            {/* Feedback to env */}
            <path d="M 820 170 L 820 205 L 100 205 L 100 168" fill="none" stroke="#6d28d9" strokeWidth="2" strokeDasharray="5,4" markerEnd="url(#arrowPurple)" />
            <text x="460" y="199" textAnchor="middle" fontSize="10.5" fill="#6d28d9" fontWeight="700">
              Dispatch / Priority Reallocation Actions + Final INFORM (Dispatch Confirmed) &rarr; Persisted to SQL Server LocalDB
            </text>
          </svg>
        </div>
      </div>

      <div className="two-col">
        <div className="card">
          <div className="card-header">
            <h3>
              <Layers size={17} color="#0f4c81" /> PEAS Specification
            </h3>
          </div>
          <table>
            <thead>
              <tr>
                <th>Component</th>
                <th>System Mapping</th>
              </tr>
            </thead>
            <tbody>
              {peas.map((row) => (
                <tr key={row.component}>
                  <td><strong>{row.component}</strong></td>
                  <td>{row.description}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="card">
          <div className="card-header">
            <h3>Task Environment Properties</h3>
          </div>
          <table>
            <thead>
              <tr>
                <th>Property</th>
                <th>Classification</th>
                <th>Rationale</th>
              </tr>
            </thead>
            <tbody>
              {props.map((row) => (
                <tr key={row.property}>
                  <td><strong>{row.property}</strong></td>
                  <td><span className="badge badge-INFORM">{row.classification}</span></td>
                  <td>{row.rationale}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <h3>
            <Database size={17} color="#0f766e" /> SQL Server LocalDB Schema (DisasterResponseMAS)
          </h3>
          <span className="badge badge-AVAILABLE">7 Tables</span>
        </div>
        <table>
          <thead>
            <tr>
              <th>Table Name</th>
              <th>Responsibility</th>
            </tr>
          </thead>
          <tbody>
            {tables.map((t) => (
              <tr key={t.table}>
                <td><strong>dbo.{t.table}</strong></td>
                <td>{t.purpose}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
