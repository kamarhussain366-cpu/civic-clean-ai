import React, { useEffect, useState, useRef } from "react";
import { Link } from "react-router-dom";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import {
  TrendingUp, Clock, AlertTriangle, CheckCircle, ShieldCheck,
  RefreshCw, BarChart2, Layers, MapPin, AlertCircle
} from "lucide-react";
import { api, getPhotoUrl } from "../services/api";

export default function ImpactDashboard({ currentUser }) {
  if (currentUser?.role !== "mcd_staff") {
    return (
      <div className="page-container" style={{ textAlign: "center", padding: "80px 20px" }}>
        <AlertCircle size={48} color="#dc2626" style={{ margin: "0 auto 16px" }} />
        <h2 style={{ fontSize: 24, fontWeight: 700, color: "#1e293b", marginBottom: 8 }}>MCD staff only</h2>
        <p style={{ color: "#64748b", marginBottom: 24 }}>
          This Municipal Impact Dashboard is restricted to authorized municipal officers.
        </p>
        <Link to="/login" className="btn-primary" style={{ display: "inline-flex" }}>
          Log In as MCD Staff
        </Link>
      </div>
    );
  }

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [data, setData] = useState({
    kpis: null,
    wards: [],
    trend: [],
    heatmap: null,
    feed: [],
  });

  const mapRef = useRef(null);
  const mapInstanceRef = useRef(null);

  const loadData = async () => {
    try {
      const [kpis, wards, trend, heatmap, feed] = await Promise.all([
        api.getAnalytics("kpis"),
        api.getAnalytics("wards"),
        api.getAnalytics("trend?days=14"),
        api.getAnalytics("heatmap"),
        api.getAnalytics("verification-feed?limit=8"),
      ]);
      setData({ kpis, wards, trend, heatmap, feed });
      setError(null);
    } catch (err) {
      console.error("Failed to load impact analytics:", err);
      setError(err.message || "Failed to load impact analytics");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
    const interval = setInterval(loadData, 30000);
    return () => clearInterval(interval);
  }, []);

  // Hotspot heat map setup with Leaflet
  useEffect(() => {
    if (!mapRef.current || !data.heatmap) return;

    if (!mapInstanceRef.current) {
      mapInstanceRef.current = L.map(mapRef.current, {
        center: [28.6139, 77.2090],
        zoom: 11,
      });

      L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
      }).addTo(mapInstanceRef.current);
    }

    const map = mapInstanceRef.current;

    // Clear previous circles
    map.eachLayer((layer) => {
      if (layer instanceof L.Circle) {
        map.removeLayer(layer);
      }
    });

    const features = data.heatmap.features || [];
    const bounds = L.latLngBounds([]);

    features.forEach((feat) => {
      const [lon, lat] = feat.geometry.coordinates;
      const props = feat.properties || {};
      const radius = 150 + Math.min((props.weight || 1) * 30, 250);
      const color = props.breached ? "#dc2626" : "#ea580c";

      const circle = L.circle([lat, lon], {
        radius,
        color,
        fillColor: color,
        fillOpacity: 0.35,
        weight: 1.5,
      }).addTo(map);

      circle.bindPopup(`
        <div style="font-size: 13px; line-height: 1.4;">
          <strong>Report #${props.id}</strong><br/>
          <span>Ward: ${props.ward || "-"}</span><br/>
          <span>Severity: ${props.severity}</span><br/>
          <span style="color: ${props.breached ? '#dc2626' : '#ea580c'}; font-weight: 600;">
            ${props.breached ? "⚠️ SLA Breached" : "Within SLA"}
          </span>
        </div>
      `);

      bounds.extend([lat, lon]);
    });

    if (features.length > 0 && bounds.isValid()) {
      map.fitBounds(bounds, { padding: [30, 30] });
    } else {
      map.setView([28.6139, 77.2090], 11);
    }

    return () => {
      if (mapInstanceRef.current) {
        mapInstanceRef.current.remove();
        mapInstanceRef.current = null;
      }
    };
  }, [data.heatmap]);

  const { kpis, wards, trend, feed } = data;

  if (loading) {
    return (
      <div className="page-container" style={{ textAlign: "center", padding: "80px 20px" }}>
        <RefreshCw size={32} className="spinner" style={{ margin: "0 auto 16px", color: "#2563eb" }} />
        <p style={{ color: "#64748b", fontWeight: 600 }}>Loading municipal impact analytics...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="page-container" style={{ textAlign: "center", padding: "80px 20px" }}>
        <AlertTriangle size={36} color="#dc2626" style={{ margin: "0 auto 16px" }} />
        <h3 style={{ fontSize: 20, fontWeight: 700, color: "#1e293b", marginBottom: 8 }}>Failed to Load Dashboard</h3>
        <p style={{ color: "#64748b", marginBottom: 20 }}>{error}</p>
        <button onClick={loadData} className="btn-primary" style={{ display: "inline-flex", gap: 8 }}>
          <RefreshCw size={16} /> Retry
        </button>
      </div>
    );
  }

  // Helper for trend chart dimensions
  const chartHeight = 160;
  const chartWidth = 600;
  const maxTrendVal = Math.max(1, ...trend.map((t) => Math.max(t.reported, t.cleaned)));
  const barWidth = 14;
  const groupSpacing = chartWidth / (trend.length || 1);

  return (
    <div className="page-container" style={{ maxWidth: 1280, margin: "0 auto", paddingBottom: 60 }}>
      {/* Header */}
      <div className="page-header" style={{ marginBottom: 24, display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <div>
          <h1 style={{ fontSize: 28, fontWeight: 800, color: "#0f172a", margin: 0 }}>
            Municipal Impact & SLA Analytics
          </h1>
          <p style={{ fontSize: 14, color: "#64748b", marginTop: 4 }}>
            Live performance, ward-level SLA compliance matrix, and remediation verification feed.
          </p>
        </div>
        <div style={{ display: "flex", gap: 12, alignItems: "center" }}>
          <button onClick={loadData} className="btn-secondary" style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
            <RefreshCw size={14} /> Refresh
          </button>
          <Link to="/admin" className="btn-primary" style={{ textDecoration: "none" }}>
            Operational View
          </Link>
        </div>
      </div>

      {/* 1. KPI Tiles */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(160px, 1fr))", gap: 14, marginBottom: 18 }}>
        <div className="stat-card">
          <span className="stat-num">{kpis?.total_incidents ?? 0}</span>
          <span className="stat-label">Total Incidents</span>
        </div>
        <div className="stat-card border-amber-200">
          <span className="stat-num text-amber-600">{kpis?.open ?? 0}</span>
          <span className="stat-label">Open</span>
        </div>
        <div className="stat-card border-blue-200">
          <span className="stat-num text-blue-600">{kpis?.in_progress ?? 0}</span>
          <span className="stat-label">In Progress</span>
        </div>
        <div className="stat-card border-emerald-200">
          <span className="stat-num text-emerald-600">{kpis?.cleaned ?? 0}</span>
          <span className="stat-label">Cleaned</span>
        </div>
        <div className="stat-card">
          <span className="stat-num">
            {kpis?.avg_resolution_hours != null ? `${kpis.avg_resolution_hours}h` : "-"}
          </span>
          <span className="stat-label">Avg Resolution</span>
        </div>
        <div className="stat-card">
          <span className="stat-num">
            {kpis?.sla_compliance_pct != null ? `${kpis.sla_compliance_pct}%` : "-"}
          </span>
          <span className="stat-label">SLA Compliance</span>
        </div>
        <div className={`stat-card ${kpis?.open_breached > 0 ? "border-red-400 bg-red-50/50" : ""}`}>
          <span className={`stat-num ${kpis?.open_breached > 0 ? "text-red-600" : "text-slate-600"}`}>
            {kpis?.open_breached ?? 0}
          </span>
          <span className="stat-label">Open Breached</span>
        </div>
      </div>

      {/* 2. Severity Strip */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 14, marginBottom: 24 }}>
        <div style={{ background: "#fef2f2", border: "1px solid #fecaca", borderRadius: 10, padding: 14, display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <div>
            <div style={{ fontSize: 12, fontWeight: 700, color: "#991b1b", textTransform: "uppercase" }}>Critical Open (24h SLA)</div>
            <div style={{ fontSize: 13, color: "#b91c1c" }}>Large garbage dumps</div>
          </div>
          <span style={{ fontSize: 26, fontWeight: 800, color: "#dc2626" }}>
            {kpis?.open_by_severity?.Critical ?? 0}
          </span>
        </div>
        <div style={{ background: "#fff7ed", border: "1px solid #fed7aa", borderRadius: 10, padding: 14, display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <div>
            <div style={{ fontSize: 12, fontWeight: 700, color: "#9a3412", textTransform: "uppercase" }}>Major Open (48h SLA)</div>
            <div style={{ fontSize: 13, color: "#c2410c" }}>Medium piles & containers</div>
          </div>
          <span style={{ fontSize: 26, fontWeight: 800, color: "#ea580c" }}>
            {kpis?.open_by_severity?.Major ?? 0}
          </span>
        </div>
        <div style={{ background: "#fefce8", border: "1px solid #fef08a", borderRadius: 10, padding: 14, display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <div>
            <div style={{ fontSize: 12, fontWeight: 700, color: "#854d0e", textTransform: "uppercase" }}>Minor Open (72h SLA)</div>
            <div style={{ fontSize: 13, color: "#a16207" }}>Small roadside litter</div>
          </div>
          <span style={{ fontSize: 26, fontWeight: 800, color: "#ca8a04" }}>
            {kpis?.open_by_severity?.Minor ?? 0}
          </span>
        </div>
      </div>

      {/* 3. Ward SLA Matrix Table */}
      <div style={{ background: "#fff", border: "1px solid #e2e8f0", borderRadius: 12, padding: 20, marginBottom: 24 }}>
        <h3 style={{ fontSize: 18, fontWeight: 700, color: "#0f172a", marginBottom: 14, display: "flex", alignItems: "center", gap: 8 }}>
          <Layers size={18} className="text-blue-600" /> Ward-Level SLA Compliance Matrix
        </h3>
        <div style={{ overflowX: "auto" }}>
          <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 14 }}>
            <thead>
              <tr style={{ background: "#f8fafc", textAlign: "left", color: "#475569", borderBottom: "2px solid #e2e8f0" }}>
                <th style={{ padding: "10px 12px" }}>Ward</th>
                <th style={{ padding: "10px 12px" }}>Total</th>
                <th style={{ padding: "10px 12px" }}>Open</th>
                <th style={{ padding: "10px 12px" }}>Cleaned</th>
                <th style={{ padding: "10px 12px" }}>Breached</th>
                <th style={{ padding: "10px 12px" }}>Avg Resolution</th>
                <th style={{ padding: "10px 12px" }}>SLA Compliance</th>
              </tr>
            </thead>
            <tbody>
              {wards.map((w) => {
                let slaColor = "#94a3b8"; // grey for "-"
                if (w.sla_pct != null) {
                  if (w.sla_pct >= 80) slaColor = "#059669"; // green
                  else if (w.sla_pct >= 50) slaColor = "#d97706"; // amber
                  else slaColor = "#dc2626"; // red
                }
                return (
                  <tr key={w.ward} style={{ borderBottom: "1px solid #f1f5f9" }}>
                    <td style={{ padding: "10px 12px", fontWeight: 600, color: "#1e293b" }}>{w.ward}</td>
                    <td style={{ padding: "10px 12px" }}>{w.total}</td>
                    <td style={{ padding: "10px 12px", color: w.open > 0 ? "#ea580c" : "#64748b" }}>{w.open}</td>
                    <td style={{ padding: "10px 12px", color: "#059669" }}>{w.cleaned}</td>
                    <td style={{ padding: "10px 12px", color: w.open_breached > 0 ? "#dc2626" : "#64748b", fontWeight: w.open_breached > 0 ? 700 : 400 }}>
                      {w.open_breached}
                    </td>
                    <td style={{ padding: "10px 12px" }}>{w.avg_resolution_hours != null ? `${w.avg_resolution_hours}h` : "-"}</td>
                    <td style={{ padding: "10px 12px", fontWeight: 700, color: slaColor }}>
                      {w.sla_pct != null ? `${w.sla_pct}%` : "-"}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* Grid: 4. 14-Day Trend Chart + 5. Hotspot Heatmap */}
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 20, marginBottom: 24 }}>
        {/* Trend chart */}
        <div style={{ background: "#fff", border: "1px solid #e2e8f0", borderRadius: 12, padding: 20 }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
            <h3 style={{ fontSize: 17, fontWeight: 700, color: "#0f172a", margin: 0, display: "flex", alignItems: "center", gap: 8 }}>
              <TrendingUp size={18} className="text-emerald-600" /> 14-Day Trend (Reported vs Cleaned)
            </h3>
            <div style={{ display: "flex", gap: 12, fontSize: 12 }}>
              <span style={{ display: "inline-flex", alignItems: "center", gap: 4 }}>
                <span style={{ width: 10, height: 10, background: "#3b82f6", display: "inline-block", borderRadius: 2 }}></span> Reported
              </span>
              <span style={{ display: "inline-flex", alignItems: "center", gap: 4 }}>
                <span style={{ width: 10, height: 10, background: "#10b981", display: "inline-block", borderRadius: 2 }}></span> Cleaned
              </span>
            </div>
          </div>

          <svg width="100%" height={chartHeight + 40} viewBox={`0 0 ${chartWidth} ${chartHeight + 40}`} preserveAspectRatio="none">
            {/* Grid lines */}
            {[0, 0.25, 0.5, 0.75, 1].map((pct, i) => {
              const y = chartHeight - pct * chartHeight;
              return (
                <line key={i} x1={0} y1={y} x2={chartWidth} y2={y} stroke="#f1f5f9" strokeWidth={1} />
              );
            })}
            {/* Grouped bars */}
            {trend.map((d, idx) => {
              const x = idx * groupSpacing + groupSpacing / 4;
              const hRep = (d.reported / maxTrendVal) * chartHeight;
              const hClean = (d.cleaned / maxTrendVal) * chartHeight;
              const dateLabel = d.date.slice(5); // MM-DD

              return (
                <g key={d.date}>
                  {/* Reported bar */}
                  <rect
                    x={x}
                    y={chartHeight - hRep}
                    width={barWidth}
                    height={Math.max(hRep, 2)}
                    fill="#3b82f6"
                    rx={2}
                  >
                    <title>{`${d.date}: ${d.reported} reported`}</title>
                  </rect>
                  {/* Cleaned bar */}
                  <rect
                    x={x + barWidth + 2}
                    y={chartHeight - hClean}
                    width={barWidth}
                    height={Math.max(hClean, 2)}
                    fill="#10b981"
                    rx={2}
                  >
                    <title>{`${d.date}: ${d.cleaned} cleaned`}</title>
                  </rect>
                  {/* Date label */}
                  {idx % 2 === 0 && (
                    <text x={x + barWidth} y={chartHeight + 20} fontSize={10} fill="#94a3b8" textAnchor="middle">
                      {dateLabel}
                    </text>
                  )}
                </g>
              );
            })}
          </svg>
        </div>

        {/* Hotspot heat map */}
        <div style={{ background: "#fff", border: "1px solid #e2e8f0", borderRadius: 12, padding: 20 }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
            <h3 style={{ fontSize: 17, fontWeight: 700, color: "#0f172a", margin: 0, display: "flex", alignItems: "center", gap: 8 }}>
              <MapPin size={18} className="text-red-500" /> Live Open Hotspots & SLA Pressure Map
            </h3>
            <div style={{ display: "flex", gap: 10, fontSize: 12 }}>
              <span style={{ display: "inline-flex", alignItems: "center", gap: 4 }}>
                <span style={{ width: 10, height: 10, background: "#ea580c", display: "inline-block", borderRadius: "50%" }}></span> Within SLA
              </span>
              <span style={{ display: "inline-flex", alignItems: "center", gap: 4 }}>
                <span style={{ width: 10, height: 10, background: "#dc2626", display: "inline-block", borderRadius: "50%" }}></span> Breached
              </span>
            </div>
          </div>
          <div ref={mapRef} style={{ height: chartHeight + 40, width: "100%", borderRadius: 8, overflow: "hidden" }}></div>
        </div>
      </div>

      {/* 6. AI Verification Feed */}
      <div style={{ background: "#fff", border: "1px solid #e2e8f0", borderRadius: 12, padding: 20 }}>
        <h3 style={{ fontSize: 18, fontWeight: 700, color: "#0f172a", marginBottom: 14, display: "flex", alignItems: "center", gap: 8 }}>
          <ShieldCheck size={18} className="text-emerald-600" /> AI Before / After Cleanup Verification Audits
        </h3>

        {feed.length === 0 ? (
          <p style={{ color: "#94a3b8", fontSize: 14 }}>No after-cleanup verification photos uploaded yet.</p>
        ) : (
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(280px, 1fr))", gap: 14 }}>
            {feed.map((item) => (
              <div key={item.id} style={{ border: "1px solid #e2e8f0", borderRadius: 8, padding: 12, background: "#f8fafc" }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
                  <span style={{ fontWeight: 700, fontSize: 14, color: "#1e293b" }}>Report #{item.id}</span>
                  <span style={{
                    fontSize: 11,
                    fontWeight: 700,
                    padding: "2px 8px",
                    borderRadius: 999,
                    color: "#fff",
                    background: item.status === "Cleaned" ? "#059669" : "#64748b"
                  }}>
                    {item.status}
                  </span>
                </div>

                <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 6, marginBottom: 8 }}>
                  <div>
                    <span style={{ fontSize: 11, color: "#64748b", display: "block", marginBottom: 2 }}>Before:</span>
                    <img
                      src={getPhotoUrl(item.photo_path)}
                      alt="before"
                      style={{ width: "100%", height: 80, objectFit: "cover", borderRadius: 4 }}
                    />
                  </div>
                  <div>
                    <span style={{ fontSize: 11, color: "#64748b", display: "block", marginBottom: 2 }}>After:</span>
                    <img
                      src={getPhotoUrl(item.after_photo_path)}
                      alt="after"
                      style={{ width: "100%", height: 80, objectFit: "cover", borderRadius: 4 }}
                    />
                  </div>
                </div>

                <div style={{ fontSize: 12, color: "#64748b" }}>
                  <span>Severity: <strong>{item.severity || "medium"}</strong></span>
                  <span style={{ float: "right" }}>
                    {item.updated_at ? item.updated_at.slice(0, 10) : "-"}
                  </span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
