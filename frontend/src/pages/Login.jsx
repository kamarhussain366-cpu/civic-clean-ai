import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { User, ShieldCheck, Mail, Lock, LogIn, UserPlus, AlertCircle, Sparkles } from "lucide-react";
import { api } from "../services/api";

export default function Login({ onLoginSuccess }) {
  const navigate = useNavigate();

  const [mode, setMode] = useState("login"); // 'login' or 'signup'
  const [role, setRole] = useState("citizen"); // 'citizen' or 'mcd_staff'
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);

    try {
      let user;
      if (mode === "login") {
        user = await api.login({ email, password });
      } else {
        user = await api.signup({ name, email, password, role });
      }

      onLoginSuccess(user);
      if (user.role === "mcd_staff") {
        navigate("/admin");
      } else {
        navigate("/");
      }
    } catch (err) {
      setError(err.message || "Authentication failed. Check your credentials.");
    } finally {
      setLoading(false);
    }
  };

  const handleDemoCitizen = () => {
    setMode("login");
    setRole("citizen");
    setEmail("citizen@example.com");
    setPassword("password123");
  };

  const handleDemoMcd = () => {
    setMode("login");
    setRole("mcd_staff");
    setEmail("mcd@delhi.gov.in");
    setPassword("admin123");
  };

  return (
    <div className="login-page-container">
      <div className="login-card">
        {/* Role Selector Tabs */}
        <div className="login-role-tabs">
          <button
            type="button"
            className={`role-tab ${role === "citizen" ? "active" : ""}`}
            onClick={() => setRole("citizen")}
          >
            <User size={16} />
            <span>Citizen Portal</span>
          </button>
          <button
            type="button"
            className={`role-tab ${role === "mcd_staff" ? "active" : ""}`}
            onClick={() => setRole("mcd_staff")}
          >
            <ShieldCheck size={16} />
            <span>MCD Staff Portal</span>
          </button>
        </div>

        <div className="login-card-content">
          <div className="login-header">
            <h2>{mode === "login" ? "Welcome Back" : "Create Account"}</h2>
            <p className="text-slate-500 text-sm">
              {role === "mcd_staff"
                ? "Access municipal sanitation tracking and crew dispatch"
                : "Submit, track, and verify cleanliness reports in your city"}
            </p>
          </div>

          {/* Quick Demo Credentials Helper */}
          <div className="demo-credentials-box">
            <div className="demo-header">
              <Sparkles size={14} className="text-purple-600" />
              <span>One-Click Hackathon Demo Fill:</span>
            </div>
            <div className="demo-buttons-row">
              <button
                type="button"
                className="btn-demo-pill"
                onClick={handleDemoCitizen}
              >
                Citizen (Rahul)
              </button>
              <button
                type="button"
                className="btn-demo-pill"
                onClick={handleDemoMcd}
              >
                MCD Officer (Rajesh)
              </button>
            </div>
          </div>

          {error && (
            <div className="alert-box alert-error">
              <AlertCircle size={16} />
              <span>{error}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="auth-form">
            {mode === "signup" && (
              <div className="form-group">
                <label className="form-label">Full Name</label>
                <div className="input-with-icon">
                  <User size={16} className="input-icon" />
                  <input
                    type="text"
                    required
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="e.g. Rahul Sharma"
                    className="text-input pl-10"
                  />
                </div>
              </div>
            )}

            <div className="form-group">
              <label className="form-label">Email Address</label>
              <div className="input-with-icon">
                <Mail size={16} className="input-icon" />
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder={role === "mcd_staff" ? "officer@delhi.gov.in" : "citizen@example.com"}
                  className="text-input pl-10"
                />
              </div>
            </div>

            <div className="form-group">
              <label className="form-label">Password</label>
              <div className="input-with-icon">
                <Lock size={16} className="input-icon" />
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="text-input pl-10"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="btn-auth-submit"
            >
              {loading ? (
                <span>Authenticating...</span>
              ) : mode === "login" ? (
                <>
                  <LogIn size={18} />
                  <span>Log In to {role === "mcd_staff" ? "MCD Dashboard" : "Citizen App"}</span>
                </>
              ) : (
                <>
                  <UserPlus size={18} />
                  <span>Sign Up as {role === "mcd_staff" ? "MCD Staff" : "Citizen"}</span>
                </>
              )}
            </button>
          </form>

          <div className="auth-switch-mode">
            {mode === "login" ? (
              <p>
                Don't have an account?{" "}
                <button
                  type="button"
                  className="btn-link"
                  onClick={() => setMode("signup")}
                >
                  Create new account
                </button>
              </p>
            ) : (
              <p>
                Already have an account?{" "}
                <button
                  type="button"
                  className="btn-link"
                  onClick={() => setMode("login")}
                >
                  Log in
                </button>
              </p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
