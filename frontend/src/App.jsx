import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  ArrowRightLeft,
  Brain,
  CheckCircle2,
  Clock,
  CloudLightning,
  LogOut,
  MapPin,
  MessageSquare,
  Network,
  Radio,
  ShieldCheck,
  Truck,
  XCircle,
} from "lucide-react";
import {
  api,
  clearAuth,
  getStoredToken,
  getStoredUser,
  saveAuth,
} from "./api.js";
import LoginPage from "./components/LoginPage.jsx";
import Sidebar from "./components/Sidebar.jsx";
import KpiRow from "./components/KpiRow.jsx";
import LiveSituationTab from "./components/LiveSituationTab.jsx";
import CommunicationLogTab from "./components/CommunicationLogTab.jsx";
import ExplainabilityTab from "./components/ExplainabilityTab.jsx";
import ArchitecturePeasTab from "./components/ArchitecturePeasTab.jsx";

const TABS = [
  { id: "situation", label: "Live Situation & Resources", icon: MapPin },
  { id: "acl", label: "Agent Communication Log (FIPA-ACL)", icon: MessageSquare },
  { id: "xai", label: "Explainable AI (XAI) Trace", icon: Brain },
  { id: "architecture", label: "System Architecture & PEAS", icon: Network },
];

function EventIcon({ category }) {
  if (category === "WEATHER") return <CloudLightning size={13} color="#0284c7" />;
  if (category === "ALERT") return <AlertTriangle size={13} color="#b91c1c" />;
  if (category === "REALLOCATION") return <ArrowRightLeft size={13} color="#6d28d9" />;
  if (category === "DISPATCH") return <Truck size={13} color="#0f766e" />;
  if (category === "REFUSE") return <XCircle size={13} color="#b91c1c" />;
  if (category === "STABILIZED") return <CheckCircle2 size={13} color="#15803d" />;
  return <Radio size={13} color="#475569" />;
}

export default function App() {
  const [user, setUser] = useState(getStoredUser());
  const [token, setToken] = useState(getStoredToken());
  const [health, setHealth] = useState(null);
  const [state, setState] = useState(null);
  const [runs, setRuns] = useState([]);
  const [activeTab, setActiveTab] = useState("situation");
  const [busy, setBusy] = useState(false);
  const [authLoading, setAuthLoading] = useState(false);
  const [error, setError] = useState("");
  const [toast, setToast] = useState("");

  // Real-time auto-simulation controls
  const [autoLive, setAutoLive] = useState(false);
  const [liveIntervalMs, setLiveIntervalMs] = useState(3500);
  const [weatherIntensity, setWeatherIntensity] = useState("DYNAMIC");
  const [lastUpdatedAt, setLastUpdatedAt] = useState("");
  const tickInFlightRef = useRef(false);

  const stampClock = () =>
    setLastUpdatedAt(
      new Date().toLocaleTimeString([], {
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
      })
    );

  const handleUnauthorized = useCallback(() => {
    clearAuth();
    setAutoLive(false);
    setToken(null);
    setUser(null);
    setState(null);
  }, []);

  const refreshData = useCallback(async () => {
    try {
      const [s, r] = await Promise.all([
        api.getState(handleUnauthorized),
        api.getRuns(handleUnauthorized),
      ]);
      setState(s);
      setRuns(r.runs || []);
      stampClock();
    } catch (err) {
      setError(err.message);
    }
  }, [handleUnauthorized]);

  useEffect(() => {
    api
      .health()
      .then((res) => setHealth(res.database))
      .catch(() => setHealth({ connected: false }));
  }, []);

  useEffect(() => {
    if (token) {
      refreshData();
    }
  }, [token, refreshData]);

  // Real-time auto-simulation interval
  useEffect(() => {
    if (!autoLive || !token) return undefined;

    const runLiveCycle = async () => {
      if (tickInFlightRef.current) return;
      tickInFlightRef.current = true;
      try {
        const s = await api.liveTick(weatherIntensity, handleUnauthorized);
        setState(s);
        stampClock();
        const r = await api.getRuns(handleUnauthorized);
        setRuns(r.runs || []);
      } catch (err) {
        setError(err.message);
        setAutoLive(false);
      } finally {
        tickInFlightRef.current = false;
      }
    };

    const timer = setInterval(runLiveCycle, liveIntervalMs);
    return () => clearInterval(timer);
  }, [autoLive, token, liveIntervalMs, weatherIntensity, handleUnauthorized]);

  const showNotice = (msg) => {
    setToast(msg);
    setTimeout(() => setToast(""), 3500);
  };

  const handleLogin = async (username, password) => {
    setAuthLoading(true);
    setError("");
    try {
      const res = await api.login(username, password);
      saveAuth(res.access_token, res.user);
      setToken(res.access_token);
      setUser(res.user);
    } catch (err) {
      setError(err.message);
    } finally {
      setAuthLoading(false);
    }
  };

  const handleLogout = async () => {
    setAutoLive(false);
    await api.logout();
    handleUnauthorized();
  };

  const handleReset = async (scenarioKey) => {
    setAutoLive(false);
    setBusy(true);
    setError("");
    try {
      const s = await api.resetScenario(scenarioKey, handleUnauthorized);
      setState(s);
      stampClock();
      const r = await api.getRuns(handleUnauthorized);
      setRuns(r.runs || []);
      showNotice(`Loaded ${s.scenario_name} (Run ${s.run_id})`);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const handleStep = async (steps) => {
    setBusy(true);
    setError("");
    try {
      const s = await api.stepSimulation(steps, handleUnauthorized);
      setState(s);
      stampClock();
      const r = await api.getRuns(handleUnauthorized);
      setRuns(r.runs || []);
      showNotice(`Executed ${steps} tick(s). Current tick: ${s.tick}`);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const handleSingleLiveTick = async () => {
    if (tickInFlightRef.current) return;
    tickInFlightRef.current = true;
    setBusy(true);
    setError("");
    try {
      const s = await api.liveTick(weatherIntensity, handleUnauthorized);
      setState(s);
      stampClock();
      const r = await api.getRuns(handleUnauthorized);
      setRuns(r.runs || []);
      showNotice(`Live weather tick #${s.tick} applied (${weatherIntensity}).`);
    } catch (err) {
      setError(err.message);
    } finally {
      tickInFlightRef.current = false;
      setBusy(false);
    }
  };

  const handleInject = async (payload) => {
    setBusy(true);
    setError("");
    try {
      const s = await api.injectEvent(payload, handleUnauthorized);
      setState(s);
      stampClock();
      const r = await api.getRuns(handleUnauthorized);
      setRuns(r.runs || []);
      showNotice(`Injected manual sensor event for ${payload.zone_id} at Tick ${s.tick}`);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  if (!token || !user) {
    return (
      <LoginPage
        onLogin={handleLogin}
        dbStatus={health}
        loading={authLoading}
        error={error}
      />
    );
  }

  const recentEvents = (state?.live_events || []).slice(0, 4);

  return (
    <div className="app-layout">
      <Sidebar
        state={state}
        runs={runs}
        busy={busy}
        autoLive={autoLive}
        liveIntervalMs={liveIntervalMs}
        weatherIntensity={weatherIntensity}
        onToggleAutoLive={() => setAutoLive((v) => !v)}
        onChangeInterval={(ms) => setLiveIntervalMs(Number(ms))}
        onChangeIntensity={(mode) => setWeatherIntensity(mode)}
        onSingleLiveTick={handleSingleLiveTick}
        onReset={handleReset}
        onStep={handleStep}
        onInject={handleInject}
      />

      <div className="main">
        <header className="topbar">
          <div>
            <h1>
              Intelligent Disaster Response &amp; Emergency Coordination System
              (EEI6320/EES6320)
            </h1>
            <p className="subtitle">
              Reg No: 622515242 | Multi-Agent System Prototype (3 Cooperating
              Agents) | SQL Server LocalDB
            </p>
          </div>
          <div className="topbar-right">
            <button
              className={`live-pill-btn ${autoLive ? "on" : "off"}`}
              onClick={() => setAutoLive((v) => !v)}
              title="Toggle Real-Time Automatic Weather & Agent Stream"
            >
              <span className={`live-dot ${autoLive ? "pulse" : ""}`} />
              {autoLive
                ? `LIVE • ${(liveIntervalMs / 1000).toFixed(1)}s`
                : "Auto-Sim OFF"}
            </button>
            {lastUpdatedAt && (
              <span className="clock-chip">
                <Clock size={13} /> {lastUpdatedAt}
              </span>
            )}
            <span className="tick-badge">Tick {state?.tick ?? 0}</span>
            <span className="user-chip">
              <ShieldCheck size={14} color="#0f766e" /> {user.username}
            </span>
            <button className="btn btn-light" onClick={handleLogout}>
              <LogOut size={14} /> Sign Out
            </button>
          </div>
        </header>

        <main className="content">
          {error && <div className="alert-banner">{error}</div>}
          {toast && <div className="info-banner">{toast}</div>}

          <KpiRow kpis={state?.kpis} autoLive={autoLive} />

          {/* Real-Time Event Feed Strip */}
          {recentEvents.length > 0 && (
            <div className={`ticker-bar ${autoLive ? "live" : ""}`}>
              <div className="ticker-label">
                <span className={`live-dot ${autoLive ? "pulse" : ""}`} />
                <Radio size={13} />
                LIVE FEED
              </div>
              <div className="ticker-items">
                {recentEvents.map((ev, idx) => (
                  <span
                    key={`${ev.tick}-${ev.category}-${idx}`}
                    className={`ticker-chip cat-${ev.category}`}
                  >
                    <EventIcon category={ev.category} />
                    <strong>T{ev.tick}</strong> {ev.message}
                  </span>
                ))}
              </div>
            </div>
          )}

          <div className="tab-bar">
            {TABS.map((t) => {
              const Icon = t.icon;
              return (
                <button
                  key={t.id}
                  className={`tab-btn ${activeTab === t.id ? "active" : ""}`}
                  onClick={() => setActiveTab(t.id)}
                >
                  <Icon size={16} />
                  {t.label}
                </button>
              );
            })}
          </div>

          {!state ? (
            <div className="card empty-state">Loading simulation state...</div>
          ) : activeTab === "situation" ? (
            <LiveSituationTab state={state} autoLive={autoLive} />
          ) : activeTab === "acl" ? (
            <CommunicationLogTab state={state} />
          ) : activeTab === "xai" ? (
            <ExplainabilityTab state={state} />
          ) : (
            <ArchitecturePeasTab state={state} />
          )}
        </main>
      </div>
    </div>
  );
}
