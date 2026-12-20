import React from "react";
import {
  AlertCircle,
  Anchor,
  Ban,
  CheckCircle2,
  Clock,
  CloudDrizzle,
  CloudLightning,
  CloudRain,
  CloudSun,
  Droplets,
  Gauge,
  HeartPulse,
  MapPin,
  Mountain,
  Route,
  Sun,
  Thermometer,
  TrendingDown,
  TrendingUp,
  Truck,
  Users,
  Waves,
  Wind,
  Wrench,
  Zap,
} from "lucide-react";

function priorityBadgeClass(tier) {
  if (!tier) return "badge-neutral";
  if (tier.startsWith("P1")) return "badge-P1";
  if (tier.startsWith("P2")) return "badge-P2";
  return "badge-P3";
}

function WeatherIcon({ condition }) {
  const text = (condition || "").toLowerCase();
  if (text.includes("cloudburst") || text.includes("thunder")) {
    return <CloudLightning size={20} color="#dc2626" />;
  }
  if (text.includes("heavy")) {
    return <CloudRain size={20} color="#2563eb" />;
  }
  if (text.includes("light")) {
    return <CloudDrizzle size={20} color="#0284c7" />;
  }
  if (text.includes("partly")) {
    return <CloudSun size={20} color="#d97706" />;
  }
  return <Sun size={20} color="#ca8a04" />;
}

function HazardIcon({ disaster, severity }) {
  if (disaster === "FLASH_FLOOD") return <Zap size={12} />;
  if (disaster === "FLOOD") return <Waves size={12} />;
  if (disaster === "LANDSLIDE") return <Mountain size={12} />;
  if (severity === "NORMAL") return <CheckCircle2 size={12} />;
  return <AlertCircle size={12} />;
}

function ResourceIcon({ typeOrId, size = 13 }) {
  const s = (typeOrId || "").toUpperCase();
  if (s.includes("BOAT")) return <Anchor size={size} color="#0284c7" />;
  if (s.includes("EXC")) return <Wrench size={size} color="#d97706" />;
  if (s.includes("MED")) return <HeartPulse size={size} color="#dc2626" />;
  return <Truck size={size} color="#0f766e" />;
}

function DeltaPill({ value, unit }) {
  if (!value || Math.abs(value) < 0.05) return null;
  const up = value > 0;
  return (
    <span className={`delta-pill ${up ? "up" : "down"}`}>
      {up ? <TrendingUp size={10} /> : <TrendingDown size={10} />}
      {up ? "+" : ""}
      {value}
      {unit}
    </span>
  );
}

function meterColor(pct) {
  if (pct >= 75) return "#dc2626";
  if (pct >= 50) return "#d97706";
  return "#0284c7";
}

export default function LiveSituationTab({ state, autoLive }) {
  const zones = state?.zones || [];
  const inventorySummary = state?.inventory_summary || [];
  const resources = state?.resources || [];
  const standby = state?.standby_queue || [];

  return (
    <div className="section-stack">
      <div className="card">
        <div className="card-header">
          <h2>
            <MapPin size={18} color="#0f4c81" /> 5 Sri Lankan District Zones — Live Weather &amp; Situation
          </h2>
          <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
            {autoLive && (
              <span className="badge badge-AVAILABLE">
                <span className="live-dot pulse" /> Streaming Live
              </span>
            )}
            <span className="badge badge-neutral">Tick {state?.tick ?? 0}</span>
          </div>
        </div>

        <div className="zone-grid">
          {zones.map((z) => {
            const cardClass =
              z.status === "STABILIZED" ? "STABILIZED" : z.severity;
            const rainPct = Math.min(100, (z.rainfall_mm_hr / 140) * 100);
            const riverPct = Math.min(100, (z.river_level_m / 10) * 100);
            const slopePct = Math.min(100, z.slope_instability_pct);

            return (
              <div key={z.zone_id} className={`zone-card ${cardClass}`}>
                <div className="zone-top">
                  <span className="zone-name">
                    {z.name} <small style={{ color: "#64748b" }}>({z.zone_id})</small>
                  </span>
                  <span className={`badge badge-${z.severity}`}>
                    {z.severity}
                  </span>
                </div>

                {/* Live Weather Strip */}
                <div className="weather-strip">
                  <div className="weather-main">
                    <WeatherIcon condition={z.weather_condition} />
                    <span>{z.weather_condition || "Partly Cloudy"}</span>
                  </div>
                  <div className="weather-metrics">
                    <span title="Temperature">
                      <Thermometer size={11} /> {z.temperature_c ?? 27}°C
                    </span>
                    <span title="Wind Speed">
                      <Wind size={11} /> {z.wind_kmh ?? 16} km/h
                    </span>
                    <span title="Humidity">
                      <Droplets size={11} /> {z.humidity_pct ?? 72}%
                    </span>
                  </div>
                </div>

                {/* Hazard & Priority Badges */}
                <div style={{ display: "flex", gap: 5, flexWrap: "wrap", margin: "8px 0" }}>
                  <span className={`badge badge-${z.status}`}>{z.status}</span>
                  {z.detected_disaster !== "NONE" && (
                    <span className="badge badge-neutral">
                      <HazardIcon disaster={z.detected_disaster} severity={z.severity} />
                      {z.detected_disaster}
                    </span>
                  )}
                  {z.priority_tier && (
                    <span className={`badge ${priorityBadgeClass(z.priority_tier)}`}>
                      {z.priority_tier}
                    </span>
                  )}
                </div>

                {/* Sensor Meters with Icons & Deltas */}
                <div className="sensor-list">
                  <div className="sensor-row">
                    <div className="sensor-head">
                      <span className="inline-icon">
                        <CloudRain size={12} color="#2563eb" /> Rain
                      </span>
                      <span className="sensor-val">
                        <strong>{z.rainfall_mm_hr} mm/h</strong>
                        <DeltaPill value={z.rainfall_delta} unit="" />
                      </span>
                    </div>
                    <div className="mini-meter">
                      <div
                        className="mini-meter-fill"
                        style={{
                          width: `${rainPct}%`,
                          background: meterColor(rainPct),
                        }}
                      />
                    </div>
                  </div>

                  <div className="sensor-row">
                    <div className="sensor-head">
                      <span className="inline-icon">
                        <Waves size={12} color="#0284c7" /> River
                      </span>
                      <span className="sensor-val">
                        <strong>{z.river_level_m} m</strong>
                        <DeltaPill value={z.river_delta} unit="" />
                      </span>
                    </div>
                    <div className="mini-meter">
                      <div
                        className="mini-meter-fill"
                        style={{
                          width: `${riverPct}%`,
                          background: meterColor(riverPct),
                        }}
                      />
                    </div>
                  </div>

                  <div className="sensor-row">
                    <div className="sensor-head">
                      <span className="inline-icon">
                        <Mountain size={12} color="#b45309" /> Slope
                      </span>
                      <span className="sensor-val">
                        <strong>{z.slope_instability_pct}%</strong>
                        <DeltaPill value={z.slope_delta} unit="" />
                      </span>
                    </div>
                    <div className="mini-meter">
                      <div
                        className="mini-meter-fill"
                        style={{
                          width: `${slopePct}%`,
                          background: meterColor(slopePct),
                        }}
                      />
                    </div>
                  </div>
                </div>

                {/* Population & Road Status */}
                <div className="zone-meta-grid">
                  <span className="inline-icon" style={{ color: z.road_blocked ? "#b91c1c" : "#15803d", fontWeight: 600 }}>
                    {z.road_blocked ? <Ban size={12} /> : <Route size={12} />}
                    {z.road_blocked ? "Road BLOCKED" : "Road Open"}
                  </span>
                  <span className="inline-icon">
                    <Gauge size={12} color="#6d28d9" />
                    Utility: <strong>{z.utility_score.toFixed(1)}</strong>
                  </span>
                  <span className="inline-icon">
                    <Users size={12} color="#475569" />
                    {z.affected_population.toLocaleString()}
                  </span>
                  <span className="inline-icon">
                    <HeartPulse size={12} color="#dc2626" />
                    Vuln: {z.vulnerable_population.toLocaleString()}
                  </span>
                </div>

                {/* Assigned Units */}
                <div className="assigned-box">
                  <div className="assigned-title">
                    <Truck size={12} /> Assigned Units
                    {z.estimated_eta_min != null && (
                      <span className="eta-tag">
                        <Clock size={10} /> ETA {z.estimated_eta_min}m
                      </span>
                    )}
                  </div>
                  {z.assigned_units.length > 0 ? (
                    <div className="unit-pills">
                      {z.assigned_units.map((uid) => (
                        <span key={uid} className="unit-pill">
                          <ResourceIcon typeOrId={uid} size={11} /> {uid}
                        </span>
                      ))}
                    </div>
                  ) : (
                    <span style={{ fontSize: "0.75rem", color: "#64748b" }}>
                      None deployed
                    </span>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {standby.length > 0 && (
        <div className="standby-box">
          <div style={{ display: "flex", alignItems: "center", gap: 8, fontWeight: 700, color: "#b91c1c", marginBottom: 6 }}>
            <AlertCircle size={17} /> Standby Queue (Refused Due to Resource Exhaustion)
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Zone</th>
                  <th>Priority</th>
                  <th>Utility</th>
                  <th>Missing Resource Type(s)</th>
                  <th>Queued Tick</th>
                </tr>
              </thead>
              <tbody>
                {standby.map((item) => (
                  <tr key={item.zone_id}>
                    <td><strong>{item.zone_name}</strong></td>
                    <td>
                      <span className={`badge ${priorityBadgeClass(item.priority_tier)}`}>
                        {item.priority_tier}
                      </span>
                    </td>
                    <td>{Number(item.utility_score).toFixed(2)}</td>
                    <td>{item.missing_resources.join(", ")}</td>
                    <td>Tick {item.queued_tick}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <div className="two-col">
        <div className="card">
          <div className="card-header">
            <h3>
              <Truck size={17} color="#0f766e" /> Resource Inventory Summary
            </h3>
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Resource Type</th>
                  <th>Total</th>
                  <th>Available</th>
                  <th>Deployed</th>
                </tr>
              </thead>
              <tbody>
                {inventorySummary.map((row) => (
                  <tr key={row.resource_type}>
                    <td>
                      <span className="inline-icon" style={{ fontWeight: 600 }}>
                        <ResourceIcon typeOrId={row.resource_type} size={15} />
                        {row.resource_type}
                      </span>
                    </td>
                    <td>{row.total}</td>
                    <td><span className="badge badge-AVAILABLE">{row.available}</span></td>
                    <td><span className="badge badge-DEPLOYED">{row.deployed}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="card">
          <div className="card-header">
            <h3>
              <Anchor size={17} color="#0284c7" /> Individual Rescue Units
            </h3>
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Unit ID</th>
                  <th>Status</th>
                  <th>Assigned Zone</th>
                  <th>Priority</th>
                  <th>ETA</th>
                </tr>
              </thead>
              <tbody>
                {resources.map((u) => (
                  <tr key={u.unit_id}>
                    <td>
                      <span className="inline-icon" style={{ fontWeight: 700 }}>
                        <ResourceIcon typeOrId={u.unit_id} size={14} />
                        {u.unit_id}
                      </span>
                    </td>
                    <td><span className={`badge badge-${u.status}`}>{u.status}</span></td>
                    <td>{u.assigned_zone_name || "Central Hub"}</td>
                    <td>
                      {u.assigned_zone_priority ? (
                        <span className={`badge ${priorityBadgeClass(u.assigned_zone_priority)}`}>
                          {u.assigned_zone_priority}
                        </span>
                      ) : (
                        "—"
                      )}
                    </td>
                    <td>{u.eta_min ? `${u.eta_min} min` : "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}
