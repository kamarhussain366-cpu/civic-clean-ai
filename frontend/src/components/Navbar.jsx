import React from "react";
import { Link, useNavigate, useLocation } from "react-router-dom";
import { Sparkles, Trash2, MapPin, ShieldCheck, LogIn, LogOut, User as UserIcon } from "lucide-react";

export default function Navbar({ currentUser, onLogout }) {
  const navigate = useNavigate();
  const location = useLocation();

  const isActive = (path) => location.pathname === path;

  return (
    <header className="navbar">
      <div className="nav-container">
        <Link to="/" className="brand-logo">
          <div className="brand-icon">
            <Trash2 size={20} className="icon-main" />
            <Sparkles size={12} className="icon-ai" />
          </div>
          <div className="brand-text">
            <span className="brand-name">Civic Clean</span>
            <span className="brand-badge">AI Ready</span>
          </div>
        </Link>

        <nav className="nav-links">
          <Link
            to="/"
            className={`nav-link ${isActive("/") ? "active" : ""}`}
          >
            Home
          </Link>
          <Link
            to="/report"
            className={`nav-link ${isActive("/report") ? "active" : ""}`}
          >
            Report Garbage
          </Link>
          <Link
            to="/my-reports"
            className={`nav-link ${isActive("/my-reports") ? "active" : ""}`}
          >
            My Reports
          </Link>
          <Link
            to="/admin"
            className={`nav-link admin-pill ${isActive("/admin") ? "active" : ""}`}
          >
            <ShieldCheck size={16} />
            MCD Dashboard
          </Link>
          {currentUser?.role === "mcd_staff" && (
            <Link
              to="/impact"
              className={`nav-link ${isActive("/impact") ? "active" : ""}`}
            >
              Impact
            </Link>
          )}
          {currentUser?.role === "mcd_staff" && (
            <Link
              to="/campaigns"
              className={`nav-link ${isActive("/campaigns") ? "active" : ""}`}
            >
              Campaigns
            </Link>
          )}
        </nav>

        <div className="nav-actions">
          {currentUser ? (
            <div className="user-profile-badge">
              <div className="user-avatar">
                <UserIcon size={16} />
              </div>
              <div className="user-meta">
                <span className="user-name">{currentUser.name}</span>
                <span className="user-role-label">
                  {currentUser.role === "mcd_staff" ? "MCD Staff" : "Citizen"}
                </span>
              </div>
              <button
                onClick={() => {
                  onLogout();
                  navigate("/login");
                }}
                className="btn-icon"
                title="Log out"
              >
                <LogOut size={16} />
              </button>
            </div>
          ) : (
            <Link to="/login" className="btn-primary-sm">
              <LogIn size={15} />
              <span>Login</span>
            </Link>
          )}
        </div>
      </div>
    </header>
  );
}
