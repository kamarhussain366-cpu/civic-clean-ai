import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Camera, CheckCircle2, Clock, MapPin, Sparkles, AlertTriangle, ArrowRight, ShieldCheck } from "lucide-react";
import { api, getPhotoUrl } from "../services/api";
import StatusBadge from "../components/StatusBadge";

export default function CitizenHome({ currentUser }) {
  const [reports, setReports] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.getAllReports()
      .then((data) => setReports(data))
      .catch((err) => console.error(err))
      .finally(() => setLoading(false));
  }, []);

  const total = reports.length;
  const cleaned = reports.filter((r) => r.status === "Cleaned").length;
  const inProgress = reports.filter((r) => r.status === "In Progress").length;
  const pending = reports.filter((r) => r.status === "Pending").length;

  return (
    <div className="home-container">
      {/* Hero Section */}
      <section className="hero-section">
        <div className="hero-content">
          <div className="hero-badge">
            <Sparkles size={16} />
            <span>AI-Driven Civic Sanitation Ecosystem</span>
          </div>
          <h1 className="hero-title">
            Spot Garbage. Snap a Photo. <br />
            <span className="text-gradient">We Alert Authorities Instantly.</span>
          </h1>
          <p className="hero-subtitle">
            Civic Clean AI empowers citizens to report illegal dumping and municipal waste in seconds.
            Geotagged reports feed straight into municipal dashboards with automated severity triage.
          </p>

          <div className="hero-actions">
            <Link to="/report" className="btn-hero-primary">
              <Camera size={22} />
              <span>Report Garbage Now</span>
            </Link>
            <Link to="/my-reports" className="btn-hero-secondary">
              <span>View My Reports</span>
              <ArrowRight size={18} />
            </Link>
          </div>
        </div>

        {/* Live Impact Stats Bar */}
        <div className="stats-grid">
          <div className="stat-card">
            <span className="stat-num">{total}</span>
            <span className="stat-label">Total Reports</span>
          </div>
          <div className="stat-card">
            <span className="stat-num text-amber-500">{pending}</span>
            <span className="stat-label">Pending Action</span>
          </div>
          <div className="stat-card">
            <span className="stat-num text-blue-500">{inProgress}</span>
            <span className="stat-label">In Progress</span>
          </div>
          <div className="stat-card">
            <span className="stat-num text-emerald-500">{cleaned}</span>
            <span className="stat-label">Cleaned & Resolved</span>
          </div>
        </div>
      </section>

      {/* Feature Highlights */}
      <section className="features-section">
        <div className="feature-card">
          <div className="feature-icon-wrap icon-blue">
            <MapPin size={24} />
          </div>
          <h3>GPS Geotagging</h3>
          <p>Instant location lock with browser geolocation or precise manual coordinate fallback.</p>
        </div>

        <div className="feature-card">
          <div className="feature-icon-wrap icon-purple">
            <Sparkles size={24} />
          </div>
          <h3>AI Architecture Ready</h3>
          <p>Schema built for automated waste classification, severity assessment, and verification models.</p>
        </div>

        <div className="feature-card">
          <div className="feature-icon-wrap icon-green">
            <ShieldCheck size={24} />
          </div>
          <h3>Direct MCD Dispatch</h3>
          <p>Direct feed to Municipal Corporation dashboards with real-time status updates from field crews.</p>
        </div>
      </section>

      {/* Recent Activity Feed */}
      <section className="recent-activity-section">
        <div className="section-header">
          <div>
            <h2>Recent Community Submissions</h2>
            <p className="section-sub">Latest civic reports logged by citizens across Delhi NCR</p>
          </div>
          <Link to="/admin" className="view-all-link">
            MCD Map View <ArrowRight size={16} />
          </Link>
        </div>

        {loading ? (
          <div className="loading-state">Loading active reports...</div>
        ) : (
          <div className="reports-grid">
            {reports.slice(0, 4).map((report) => (
              <div key={report.id} className="report-card">
                <div className="card-image-wrap">
                  <img
                    src={getPhotoUrl(report.photo_path)}
                    alt="Report"
                    className="card-thumb"
                  />
                  <div className="card-badge-pos">
                    <StatusBadge status={report.status} size="sm" />
                  </div>
                </div>
                <div className="card-content">
                  <div className="card-coords">
                    <MapPin size={14} />
                    <span>{report.latitude.toFixed(4)}, {report.longitude.toFixed(4)}</span>
                  </div>
                  <p className="card-desc">
                    {report.description || "No description provided"}
                  </p>
                  <div className="card-footer">
                    <span className="card-date">
                      {new Date(report.created_at).toLocaleDateString()}
                    </span>
                    <span className="card-severity">
                      Severity: <strong>{report.severity || "Medium"}</strong>
                    </span>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
