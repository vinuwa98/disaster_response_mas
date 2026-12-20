import React, { useState } from "react";
import {
  AlertOctagon,
  ChevronDown,
  ChevronRight,
  CloudLightning,
  CloudRain,
  Database,
  FastForward,
  History,
  MapPin,
  Mountain,
  Pause,
  Play,
  Radio,
  RotateCcw,
  Sliders,
  Waves,
  Zap,
} from "lucide-react";

export default function Sidebar({
  state,
  runs,
  busy,
  autoLive,
  liveIntervalMs,
  weatherIntensity,
  onToggleAutoLive,
  onChangeInterval,
  onChangeIntensity,
  onSingleLiveTick,
  onReset,
  onStep,
  onInject,
}) {
  const scenarios = state?.scenarios || [];
  const zones = state?.zones || [];
  const [selectedScenario, setSelectedScenario] = useState(
    state?.scenario_key || "preset_1"
  );
  const [injectOpen, setInjectOpen] = useState(false);

  const [zoneId, setZoneId] = useState("RAT");
  const [rainfall, setRainfall] = useState(115);
  const [river, setRiver] = useState(8.0);
  const [slope, setSlope] = useState(30);
  const [roadBlocked, setRoadBlocked] = useState(true);

  const activeScenarioObj =
    scenarios.find((s) => s.key === selectedScenario) || scenarios[0];

  const handleInjectSubmit = (e) => {
    e.preventDefault();
    onInject({
      zone_id: zoneId,
      rainfall_mm_hr: Number(rainfall),
      river_level_m: Number(river),
      slope_instability_pct: Number(slope),
      road_blocked: Boolean(roadBlocked),
    });
  };

  const db = state?.db_status;

  return (
    <aside className="sidebar">
      {/* Real-Time Weather & Auto-Simulation */}
      <div className={`sidebar-section ${autoLive ? "live-glow" : ""}`}>
        <div className="sidebar-title">
          <Radio size={14} /> Real-Time Live Weather
        </div>

        <button
          className={`btn btn-full live-toggle-btn ${autoLive ? "active" : ""}`}
          onClick={onToggleAutoLive}
        >
          {autoLive ? (
            <>
              <Pause size={15} /> Pause Real-Time Stream
            </>
          ) : (
            <>
              <Play size={15} /> Start Real-Time Stream
            </>
          )}
        </button>

        <div className="form-field" style={{ marginTop: 10 }}>
          <label>
            <span className="inline-icon"><CloudLightning size={12} /> Weather Dynamics</span>
          </label>
          <select
            value={weatherIntensity}
            onChange={(e) => onChangeIntensity(e.target.value)}
          >
            <option value="DYNAMIC">Dynamic Monsoon (Mixed)</option>
            <option value="MONSOON">Heavy Monsoon Floods</option>
            <option value="SEVERE">Severe Multi-Hazard Storm</option>
            <option value="CALM">Calm &amp; Recovery Mode</option>
          </select>
        </div>

        <div className="form-field" style={{ marginBottom: 8 }}>
          <label>
            <span>Auto-Update Speed</span>
            <strong>{(liveIntervalMs / 1000).toFixed(1)}s</strong>
          </label>
          <select
            value={liveIntervalMs}
            onChange={(e) => onChangeInterval(e.target.value)}
          >
            <option value={2000}>Fast (Every 2.0 sec)</option>
            <option value={3500}>Normal (Every 3.5 sec)</option>
            <option value={6000}>Slow (Every 6.0 sec)</option>
          </select>
        </div>

        <button
          className="btn btn-outline btn-full"
          onClick={onSingleLiveTick}
          disabled={busy}
        >
          <CloudRain size={14} /> Trigger 1 Live Weather Shift
        </button>

        <p className="scenario-desc">
          When ON, weather, river levels, slope risk &amp; roads shift automatically
          every cycle while all 3 agents react live.
        </p>
      </div>

      {/* Scenario Presets */}
      <div className="sidebar-section">
        <div className="sidebar-title">
          <Sliders size={14} /> Scenario Presets
        </div>
        <select
          value={selectedScenario}
          onChange={(e) => setSelectedScenario(e.target.value)}
          disabled={busy}
        >
          {scenarios.map((sc) => (
            <option key={sc.key} value={sc.key}>
              {sc.name}
            </option>
          ))}
        </select>
        {activeScenarioObj && (
          <p className="scenario-desc">{activeScenarioObj.description}</p>
        )}

        <div className="btn-stack" style={{ marginTop: 12 }}>
          <button
            className="btn btn-outline btn-full"
            onClick={() => onReset(selectedScenario)}
            disabled={busy}
          >
            <RotateCcw size={15} /> Load / Reset Scenario
          </button>
          <button
            className="btn btn-accent btn-full"
            onClick={() => onStep(1)}
            disabled={busy}
          >
            <Play size={15} /> Run Next Step (1 Tick)
          </button>
          <button
            className="btn btn-teal btn-full"
            onClick={() => onStep(3)}
            disabled={busy}
          >
            <FastForward size={15} /> Auto-Run 3 Steps
          </button>
        </div>
      </div>

      {/* Manual Emergency Injection */}
      <div className="sidebar-section">
        <div
          className="sidebar-title"
          style={{ cursor: "pointer", marginBottom: injectOpen ? 10 : 0 }}
          onClick={() => setInjectOpen((v) => !v)}
        >
          {injectOpen ? <ChevronDown size={15} /> : <ChevronRight size={15} />}
          <Zap size={14} /> Manual Emergency Injection
        </div>

        {injectOpen && (
          <form onSubmit={handleInjectSubmit}>
            <p className="scenario-desc" style={{ marginTop: 0, marginBottom: 10 }}>
              Live Viva Q&amp;A override: inject sensor readings and trigger all 3
              agents immediately.
            </p>
            <div className="form-field">
              <label>
                <span className="inline-icon"><MapPin size={12} /> Target Zone</span>
              </label>
              <select
                value={zoneId}
                onChange={(e) => setZoneId(e.target.value)}
              >
                {zones.map((z) => (
                  <option key={z.zone_id} value={z.zone_id}>
                    {z.name} ({z.zone_id})
                  </option>
                ))}
              </select>
            </div>

            <div className="form-field">
              <label>
                <span className="inline-icon"><CloudRain size={12} /> Rainfall</span>
                <strong>{rainfall} mm/hr</strong>
              </label>
              <input
                type="range"
                min="0"
                max="160"
                value={rainfall}
                onChange={(e) => setRainfall(e.target.value)}
              />
            </div>

            <div className="form-field">
              <label>
                <span className="inline-icon"><Waves size={12} /> River Water Level</span>
                <strong>{Number(river).toFixed(1)} m</strong>
              </label>
              <input
                type="range"
                min="1"
                max="12"
                step="0.1"
                value={river}
                onChange={(e) => setRiver(e.target.value)}
              />
            </div>

            <div className="form-field">
              <label>
                <span className="inline-icon"><Mountain size={12} /> Slope Instability</span>
                <strong>{slope}%</strong>
              </label>
              <input
                type="range"
                min="0"
                max="100"
                value={slope}
                onChange={(e) => setSlope(e.target.value)}
              />
            </div>

            <label className="checkbox-row">
              <input
                type="checkbox"
                checked={roadBlocked}
                onChange={(e) => setRoadBlocked(e.target.checked)}
              />
              <AlertOctagon size={14} color="#f87171" />
              Road Blocked (+35m ETA / High Isolation)
            </label>

            <button
              type="submit"
              className="btn btn-primary btn-full"
              disabled={busy}
            >
              <Zap size={14} /> Inject Sensor Event &amp; Trigger Agents
            </button>
          </form>
        )}
      </div>

      {/* SQL Server LocalDB Status */}
      <div className="sidebar-section">
        <div className="sidebar-title">
          <Database size={14} /> SQL Server LocalDB Status
        </div>
        <span className={`db-pill ${db?.connected ? "ok" : "err"}`}>
          {db?.connected ? "Connected" : "Disconnected"}
        </span>
        <div className="scenario-desc" style={{ marginTop: 8 }}>
          <div>
            <strong>Server:</strong> {db?.server || "(localdb)\\MSSQLLocalDB"}
          </div>
          <div>
            <strong>Database:</strong> {db?.database || "DisasterResponseMAS"}
          </div>
          <div>
            <strong>Run ID:</strong> {state?.run_id}
          </div>
        </div>
      </div>

      {/* Persisted Runs */}
      <div className="sidebar-section">
        <div className="sidebar-title">
          <History size={14} /> Persisted Runs ({runs.length})
        </div>
        <div className="runs-list">
          {runs.length === 0 ? (
            <div className="scenario-desc">No runs saved yet.</div>
          ) : (
            runs.slice(0, 6).map((r) => (
              <div key={r.run_id} className="run-item">
                <strong>
                  {r.run_id} &bull; Tick {r.current_tick}
                </strong>
                <span>{r.scenario_name}</span>
              </div>
            ))
          )}
        </div>
      </div>
    </aside>
  );
}
