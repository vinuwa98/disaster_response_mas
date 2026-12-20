import React, { useState } from "react";
import { Database, Lock, ShieldAlert } from "lucide-react";

export default function LoginPage({ onLogin, dbStatus, loading, error }) {
  const [username, setUsername] = useState("Admin@DMS.lk");
  const [password, setPassword] = useState("");

  const handleSubmit = (e) => {
    e.preventDefault();
    onLogin(username.trim(), password);
  };

  const dbConnected = dbStatus?.connected;

  return (
    <div className="login-shell">
      <div className="login-card">
        <div className="login-brand">
          <div className="login-icon">
            <ShieldAlert size={26} />
          </div>
          <div>
            <h1>Disaster Response &amp; Emergency Coordination System</h1>
            <p>EEI6320 / EES6320 &bull; Reg No: 622515242 &bull; Multi-Agent System</p>
          </div>
        </div>

        {error && (
          <div className="alert-banner" style={{ marginBottom: 14 }}>
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit}>
          <label htmlFor="username">Operator Username</label>
          <input
            id="username"
            type="email"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            placeholder="Admin@DMS.lk"
            autoComplete="username"
            required
          />

          <label htmlFor="password">Password</label>
          <input
            id="password"
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="Enter password"
            autoComplete="current-password"
            required
          />

          <button
            type="submit"
            className="btn btn-primary btn-full"
            disabled={loading}
          >
            <Lock size={16} />
            {loading ? "Signing in..." : "Sign In to Operations Console"}
          </button>
        </form>

        <div className="login-meta">
          <div>
            Default viva account: <strong>Admin@DMS.lk</strong> /{" "}
            <strong>Admin@1234</strong>
          </div>
          <div>
            <span className={`db-pill ${dbConnected ? "ok" : "err"}`}>
              <Database size={13} />
              {dbConnected
                ? `SQL Server LocalDB Connected (${dbStatus.database})`
                : "Backend / LocalDB Check Pending"}
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}
