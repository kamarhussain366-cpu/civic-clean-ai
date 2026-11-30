import React, { useEffect, useRef, useState } from "react";
import { api } from "../services/api";
import "leaflet/dist/leaflet.css";

const CREW_COLORS = ["#2563eb", "#16a34a", "#d97706", "#dc2626", "#7c3aed"];

function KpiTile({ label, value, sub }) {
  return (
    <div style={{
      background: "#f8fafc", border: "1px solid #e2e8f0", borderRadius: 10,
      padding: "18px 22px", minWidth: 140, flex: "1 1 140px"
    }}>
      <div style={{ fontSize: 26, fontWeight: 700, color: "#1e293b" }}>
        {value !== null && value !== undefined ? value : "-"}
      </div>
      <div style={{ fontSize: 13, color: "#64748b", marginTop: 2 }}>{label}</div>
      {sub && <div style={{ fontSize: 11, color: "#94a3b8", marginTop: 4 }}>{sub}</div>}
    </div>
  );
}

export default function CampaignPlanner({ currentUser }) {
  const [kpis, setKpis] = useState(null);
  const [campaigns, setCampaigns] = useState([]);
  const [plans, setPlans] = useState([]);
  const [planning, setPlanning] = useState(false);
  const [planMsg, setPlanMsg] = useState(null);
  const [error, setError] = useState(null);
  const mapRef = useRef(null);
  const leafletMapRef = useRef(null);

  const isStaff = currentUser?.role === "mcd_staff";

  const loadData = async () => {
    try {
      const [k, c, p] = await Promise.all([
        api.getCampaignKpis(),
        api.getCampaigns(),
        api.getCampaignPlans(),
      ]);
      setKpis(k);
      setCampaigns(c);
      setPlans(p);
    } catch (e) {
      setError(e.message);
    }
  };

  useEffect(() => { loadData(); }, []);

  // Leaflet map
  useEffect(() => {
    if (!mapRef.current) return;
    if (!plans.length) return;

    // Lazy-load Leaflet
    import("leaflet").then((L) => {
      const Leaflet = L.default || L;

      // Fix default icon
      delete Leaflet.Icon.Default.prototype._getIconUrl;
      Leaflet.Icon.Default.mergeOptions({
        iconRetinaUrl: "https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon-2x.png",
        iconUrl: "https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon.png",
        shadowUrl: "https://unpkg.com/leaflet@1.9.4/dist/images/marker-shadow.png",
      });

      if (leafletMapRef.current) {
        leafletMapRef.current.remove();
        leafletMapRef.current = null;
      }

      const map = Leaflet.map(mapRef.current).setView([28.6139, 77.209], 11);
      leafletMapRef.current = map;

      Leaflet.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        attribution: "© OpenStreetMap contributors",
      }).addTo(map);

      // Group plans by crew+day
      const crewDayGroups = {};
      plans.forEach((p) => {
        const key = `${p.crew}_${p.day_offset}`;
        if (!crewDayGroups[key]) crewDayGroups[key] = { crew: p.crew, day: p.day_offset, stops: [] };
        crewDayGroups[key].stops.push(p);
      });

      Object.values(crewDayGroups).forEach((group) => {
        const color = CREW_COLORS[(group.crew - 1) % CREW_COLORS.length];
        const sorted = [...group.stops].sort((a, b) => a.stop_order - b.stop_order);
        const latlngs = sorted.map((s) => [s.lat, s.lon]);

        if (latlngs.length > 1) {
          Leaflet.polyline(latlngs, { color, weight: 3, opacity: 0.75 }).addTo(map);
        }

        sorted.forEach((stop, idx) => {
          const icon = Leaflet.divIcon({
            className: "",
            html: `<div style="background:${color};color:#fff;border-radius:50%;width:26px;height:26px;
                   display:flex;align-items:center;justify-content:center;font-size:12px;
                   font-weight:700;border:2px solid #fff;box-shadow:0 1px 4px rgba(0,0,0,.4)">${idx + 1}</div>`,
            iconSize: [26, 26],
            iconAnchor: [13, 13],
          });
          Leaflet.marker([stop.lat, stop.lon], { icon })
            .addTo(map)
            .bindPopup(
              `<b>Crew ${group.crew} • Day ${group.day + 1} • Stop ${idx + 1}</b><br/>` +
              `${stop.location_name || "Site"}<br/><em>${stop.risk_label || ""}</em>` +
              `<br/>${stop.lat.toFixed(5)}, ${stop.lon.toFixed(5)}`
            );
        });
      });
    });

    return () => {
      if (leafletMapRef.current) {
        leafletMapRef.current.remove();
        leafletMapRef.current = null;
      }
    };
  }, [plans]);

  const handlePlan = async () => {
    setPlanning(true);
    setPlanMsg(null);
    setError(null);
    try {
      const res = await api.planCampaigns();
      setPlanMsg(
        `Plan generated: ${res.campaigns_scheduled} campaign(s), ` +
        `${res.plans_inserted} stops, ${res.nudges_sent} nudges sent.`
      );
      await loadData();
    } catch (e) {
      setError(e.message);
    } finally {
      setPlanning(false);
    }
  };

  if (!isStaff) {
    return (
      <div className="page-container">
        <div className="empty-state">
          <h3>Access Restricted</h3>
          <p>Campaign Planner is only available to MCD staff.</p>
        </div>
      </div>
    );
  }

  return (
    <div className="page-container">
      {/* Header */}
      <div className="page-header" style={{ marginBottom: 24 }}>
        <div>
          <h1>Campaign Planner</h1>
          <p className="page-sub">
            AI-recommended cleanup campaigns from hotspot predictions.
            Heuristic schedule; reduction is measured against visiting sites in priority order.
          </p>
        </div>
        <button
          className="btn-primary"
          onClick={handlePlan}
          disabled={planning}
          style={{ minWidth: 160 }}
        >
          {planning ? "Planning…" : "⚙ Generate Plan"}
        </button>
      </div>

      {planMsg && (
        <div style={{
          background: "#dcfce7", border: "1px solid #86efac", borderRadius: 8,
          padding: "10px 16px", marginBottom: 16, color: "#166534"
        }}>
          ✓ {planMsg}
        </div>
      )}
      {error && (
        <div style={{
          background: "#fef2f2", border: "1px solid #fca5a5", borderRadius: 8,
          padding: "10px 16px", marginBottom: 16, color: "#991b1b"
        }}>
          ✗ {error}
        </div>
      )}

      {/* KPI Tiles */}
      {kpis && (
        <div style={{ display: "flex", flexWrap: "wrap", gap: 14, marginBottom: 28 }}>
          <KpiTile label="Total Campaigns" value={kpis.total_campaigns} />
          <KpiTile label="Scheduled" value={kpis.scheduled} />
          <KpiTile label="Completed" value={kpis.completed} />
          <KpiTile label="Total Stops" value={kpis.total_stops} />
          <KpiTile label="Nudges Sent" value={kpis.nudges_sent} />
          <KpiTile
            label="Citizen Join Rate"
            value={kpis.join_rate_pct !== null ? `${kpis.join_rate_pct}%` : null}
            sub="of responded nudges"
          />
        </div>
      )}

      {/* Schedule Table */}
      {campaigns.length > 0 ? (
        <div style={{ marginBottom: 28, overflowX: "auto" }}>
          <h2 style={{ fontSize: 16, fontWeight: 600, marginBottom: 12 }}>Schedule</h2>
          <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13 }}>
            <thead>
              <tr style={{ background: "#f1f5f9" }}>
                {["ID", "Location", "Date", "Status", "Stops"].map((h) => (
                  <th key={h} style={{ padding: "8px 12px", textAlign: "left", fontWeight: 600,
                    borderBottom: "1px solid #e2e8f0", color: "#475569" }}>
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {campaigns.map((c) => (
                <tr key={c.id} style={{ borderBottom: "1px solid #f1f5f9" }}>
                  <td style={{ padding: "8px 12px", color: "#64748b" }}>#{c.id}</td>
                  <td style={{ padding: "8px 12px" }}>{c.location || "-"}</td>
                  <td style={{ padding: "8px 12px" }}>{c.scheduled_date || "-"}</td>
                  <td style={{ padding: "8px 12px" }}>
                    <span style={{
                      padding: "2px 8px", borderRadius: 12, fontSize: 11, fontWeight: 600,
                      background: c.status === "Completed" ? "#dcfce7" :
                                  c.status === "Scheduled" ? "#dbeafe" : "#f1f5f9",
                      color: c.status === "Completed" ? "#166534" :
                             c.status === "Scheduled" ? "#1d4ed8" : "#64748b"
                    }}>
                      {c.status}
                    </span>
                  </td>
                  <td style={{ padding: "8px 12px" }}>{c.stop_count ?? 0}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="empty-state" style={{ marginBottom: 28 }}>
          <p>No campaigns yet. Click "Generate Plan" to create one from hotspot data.</p>
        </div>
      )}

      {/* Leaflet Map */}
      {plans.length > 0 && (
        <div style={{ marginBottom: 28 }}>
          <h2 style={{ fontSize: 16, fontWeight: 600, marginBottom: 8 }}>Crew Routes Map</h2>
          <div style={{ fontSize: 12, color: "#64748b", marginBottom: 8 }}>
            {CREW_COLORS.slice(0, 4).map((c, i) => (
              <span key={i} style={{ marginRight: 14 }}>
                <span style={{
                  display: "inline-block", width: 12, height: 12, borderRadius: "50%",
                  background: c, marginRight: 4, verticalAlign: "middle"
                }} />
                Crew {i + 1}
              </span>
            ))}
          </div>
          <div
            ref={mapRef}
            style={{ height: 420, borderRadius: 12, border: "1px solid #e2e8f0", overflow: "hidden" }}
          />
        </div>
      )}
    </div>
  );
}
