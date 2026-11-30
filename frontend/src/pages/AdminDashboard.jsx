import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  ShieldCheck, Map, List, RefreshCw, Wand2, Truck, Navigation,
  RotateCcw, AlertCircle, CheckCircle2, ChevronRight, MapPin, Gauge,
  Flame, TrendingUp, Sparkles, Target, Layers
} from "lucide-react";
import { api, getPhotoUrl } from "../services/api";
import StatusBadge from "../components/StatusBadge";
import VerificationBadge, { formatSeverity, getSeverityClass } from "../components/VerificationBadge";
import FraudBadge from "../components/FraudBadge";
import MapView from "../components/MapView";
import ReportModal from "../components/ReportModal";

const TRUCK_THEMES = [
  { border: "border-blue-500", headerBg: "bg-blue-50", text: "text-blue-700", badge: "badge-blue" },
  { border: "border-orange-500", headerBg: "bg-orange-50", text: "text-orange-700", badge: "badge-orange" },
  { border: "border-purple-500", headerBg: "bg-purple-50", text: "text-purple-700", badge: "badge-purple" },
  { border: "border-emerald-500", headerBg: "bg-emerald-50", text: "text-emerald-700", badge: "badge-emerald" },
];

export default function AdminDashboard({ currentUser }) {
  const [reports, setReports] = useState([]);
  const [loading, setLoading] = useState(true);
  const [viewMode, setViewMode] = useState("map"); // 'map' or 'table'
  const [activeTab, setActiveTab] = useState("all"); // 'all', 'review', 'accepted'
  const [statusFilter, setStatusFilter] = useState("all");
  const [severityFilter, setSeverityFilter] = useState("all");
  const [selectedReport, setSelectedReport] = useState(null);
  const [processingIds, setProcessingIds] = useState(new Set());

  // Module 2 - Routing State
  const [showRoutePanel, setShowRoutePanel] = useState(false);
  const [depotLat, setDepotLat] = useState("28.6328"); // Central Delhi MCD Headquarters (Connaught Place)
  const [depotLon, setDepotLon] = useState("77.2197");
  const [numTrucks, setNumTrucks] = useState("2");
  const [routesData, setRoutesData] = useState(null);
  const [isOptimizing, setIsOptimizing] = useState(false);
  const [routeError, setRouteError] = useState("");

  // Module 3 - Predictive Hotspots State
  const [showHotspots, setShowHotspots] = useState(false);
  const [hotspotsData, setHotspotsData] = useState([]);
  const [isPredictingHotspots, setIsPredictingHotspots] = useState(false);
  const [focusLocation, setFocusLocation] = useState(null);
  const [hotspotNotice, setHotspotNotice] = useState("");

  // Module 7 - Segregation Summary State
  const [segSummary, setSegSummary] = useState(null);

  const fetchReports = () => {
    setLoading(true);
    api.getAllReports()
      .then((data) => setReports(data))
      .catch((err) => console.error("Error loading reports:", err))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    fetchReports();
    api.getSegregationSummary().then(setSegSummary).catch(() => {});
  }, []);

  const handleUpdateStatus = async (reportId, payloadOrStatus) => {
    const payload = typeof payloadOrStatus === "string" ? { status: payloadOrStatus } : payloadOrStatus;
    await api.updateReport(reportId, payload);
    fetchReports();
  };

  const handleVerifyReport = async (reportId) => {
    setProcessingIds((prev) => new Set(prev).add(reportId));
    try {
      const response = await api.verifyReport(reportId);
      setReports((prev) =>
        prev.map((r) => (r.id === reportId ? response.report : r))
      );
      if (selectedReport && selectedReport.id === reportId) {
        setSelectedReport(response.report);
      }
    } catch (err) {
      alert("Failed to run AI verification: " + err.message);
    } finally {
      setProcessingIds((prev) => {
        const next = new Set(prev);
        next.delete(reportId);
        return next;
      });
    }
  };

  // Module 2: Trigger Route Optimization
  const handleGenerateRoutes = async (e) => {
    if (e) e.preventDefault();
    setRouteError("");

    const latNum = parseFloat(depotLat);
    const lonNum = parseFloat(depotLon);
    const trucksNum = parseInt(numTrucks, 10);

    if (isNaN(latNum) || isNaN(lonNum)) {
      setRouteError("Please enter valid numeric latitude and longitude for the depot.");
      return;
    }

    setIsOptimizing(true);
    setViewMode("map");
    try {
      const data = await api.optimizeRoutes(latNum, lonNum, trucksNum);
      setRoutesData(data);
      setShowRoutePanel(true);
    } catch (err) {
      setRouteError(err.message || "Failed to compute optimal routes.");
    } finally {
      setIsOptimizing(false);
    }
  };

  const handleResetRoutes = () => {
    setRoutesData(null);
    setRouteError("");
  };

  // Module 3: Toggle & Fetch Hotspot Risk Forecasts
  const handleToggleHotspots = async () => {
    if (showHotspots) {
      setShowHotspots(false);
      return;
    }

    setShowHotspots(true);
    setViewMode("map");

    if (hotspotsData.length === 0) {
      setIsPredictingHotspots(true);
      try {
        const res = await api.predictHotspots();
        setHotspotsData(res.hotspots || []);
        if (res.cached) {
          setHotspotNotice(`Cached predictions loaded (updated ${Math.round(res.cache_age_seconds / 60)}m ago)`);
        } else {
          setHotspotNotice("Fresh DBSCAN clusters & time-series forecasts computed.");
        }
      } catch (err) {
        alert("Failed to fetch hotspot predictions: " + err.message);
      } finally {
        setIsPredictingHotspots(false);
      }
    }
  };

  const handleFocusHotspot = (hotspot) => {
    setViewMode("map");
    setFocusLocation({ lat: hotspot.centroid_lat, lon: hotspot.centroid_lon });
  };

  const filteredReports = reports.filter((r) => {
    // Tab filter for Module 4 Fraud Review
    if (activeTab === "review" && r.fraud_decision !== "REVIEW") {
      return false;
    }
    if (activeTab === "accepted" && r.fraud_decision !== "ACCEPT") {
      return false;
    }

    if (statusFilter !== "all" && r.status.toLowerCase().replace(" ", "") !== statusFilter.toLowerCase().replace(" ", "")) {
      return false;
    }
    if (severityFilter !== "all") {
      const formatted = formatSeverity(r.severity).toLowerCase().replace(" ", "_");
      if (formatted !== severityFilter.toLowerCase().replace(" ", "_")) {
        return false;
      }
    }
    return true;
  });

  const total = reports.length;
  const pending = reports.filter((r) => r.status === "Pending").length;
  const inProgress = reports.filter((r) => r.status === "In Progress").length;
  const cleaned = reports.filter((r) => r.status === "Cleaned").length;
  const reviewCount = reports.filter((r) => r.fraud_decision === "REVIEW").length;
  const verifiedCount = reports.filter((r) => r.is_verified).length;

  return (
    <div className="admin-page-container">
      {/* Top Banner / Role Notification */}
      <div className="admin-header-row">
        <div>
          <div className="admin-title-badge">
            <ShieldCheck size={20} className="text-blue-600" />
            <h1>MCD Sanitation Control Center</h1>
          </div>
          <p className="page-sub">
            Municipal Corporation of Delhi — Real-Time Fleet Dispatch, AI Verification & Predictive Hotspots
          </p>
        </div>

        <div className="admin-header-actions">
          {/* Module 3 Predictive Hotspots Toggle */}
          <button
            onClick={handleToggleHotspots}
            className={`btn-hotspot-cta ${showHotspots ? "active" : ""}`}
            title="DBSCAN Clustering & Time-Series Risk Forecasting (Module 3)"
          >
            <Flame size={17} className={isPredictingHotspots ? "spinner" : ""} />
            <span>{showHotspots ? "Hotspot Overlays Active" : "Predict Hotspots (AI)"}</span>
          </button>

          {/* Module 2 Optimization Button */}
          <button
            onClick={() => setShowRoutePanel(!showRoutePanel)}
            className={`btn-optimize-cta ${showRoutePanel ? "active" : ""}`}
            title="Open OR-Tools VRP Vehicle Dispatch Optimizer (Module 2)"
          >
            <Truck size={17} />
            <span>{showRoutePanel ? "Routing Panel Active" : "Generate Optimal Routes"}</span>
          </button>

          <button onClick={fetchReports} className="btn-secondary" title="Refresh Reports">
            <RefreshCw size={16} className={loading ? "spinner" : ""} />
            <span>Refresh</span>
          </button>

          {!currentUser || currentUser.role !== "mcd_staff" ? (
            <Link to="/login" className="btn-admin-login-cta">
              <span>Login as MCD Staff</span>
            </Link>
          ) : (
            <div className="staff-active-tag">
              <span className="dot-online"></span>
              <span>Logged in: {currentUser.name}</span>
            </div>
          )}
        </div>
      </div>

      {/* KPI Cards */}
      <div className="stats-grid mb-6">
        <div className="stat-card" onClick={() => setActiveTab("all")} style={{ cursor: "pointer" }}>
          <span className="stat-num">{total}</span>
          <span className="stat-label">Total Citizen Reports</span>
        </div>
        <div className="stat-card border-purple-200">
          <span className="stat-num text-purple-600">{verifiedCount}</span>
          <span className="stat-label">AI Verified ({total ? Math.round((verifiedCount / total) * 100) : 0}%)</span>
        </div>
        <div className="stat-card border-amber-200">
          <span className="stat-num text-amber-500">{pending + inProgress}</span>
          <span className="stat-label">Needing Pickup</span>
        </div>
        <div
          className={`stat-card ${reviewCount > 0 ? "border-amber-400 bg-amber-50/50" : "border-slate-200"}`}
          onClick={() => setActiveTab("review")}
          style={{ cursor: "pointer" }}
          title="Module 4: Borderline duplicate/near-hash cases needing manual check"
        >
          <span className={`stat-num ${reviewCount > 0 ? "text-amber-600" : "text-slate-600"}`}>
            {reviewCount}
          </span>
          <span className="stat-label">
            {reviewCount > 0 ? "⚠️ Needs Review (Mod 4)" : "Needs Review"}
          </span>
        </div>
        <div className="stat-card border-indigo-200" title="Module 7: Source Segregation Compliance Check">
          <span className="stat-num text-indigo-600">
            {segSummary?.mixed_rate != null ? `${Math.round(segSummary.mixed_rate * 100)}%` : "N/A"}
          </span>
          <span className="stat-label">
            Mixed Waste Rate ({segSummary?.counts?.MIXED || 0}M / {segSummary?.counts?.SEGREGATED || 0}S)
          </span>
        </div>
      </div>

      {/* MODULE 2: Interactive Route Optimizer Config Panel */}
      {showRoutePanel && (
        <div className="vrp-optimizer-card mb-6">
          <div className="vrp-header">
            <div className="flex items-center gap-2">
              <div className="vrp-badge-icon">
                <Navigation size={18} />
              </div>
              <div>
                <h3>Google OR-Tools Fleet Route Optimizer (Module 2)</h3>
                <p className="text-xs text-slate-500">
                  Computes shortest multi-vehicle TSP/VRP visiting all {pending + inProgress} unresolved reports from depot
                </p>
              </div>
            </div>

            {routesData && (
              <button onClick={handleResetRoutes} className="btn-reset-routes" title="Clear Computed Routes">
                <RotateCcw size={14} /> Clear Polylines
              </button>
            )}
          </div>

          {routeError && (
            <div className="alert-box alert-error mt-3">
              <AlertCircle size={16} />
              <span>{routeError}</span>
            </div>
          )}

          <form onSubmit={handleGenerateRoutes} className="vrp-config-form">
            <div className="vrp-input-col">
              <label className="text-xs font-semibold text-slate-600">Depot Latitude</label>
              <input
                type="text"
                value={depotLat}
                onChange={(e) => setDepotLat(e.target.value)}
                placeholder="28.6328"
                className="text-input text-xs"
                required
              />
            </div>

            <div className="vrp-input-col">
              <label className="text-xs font-semibold text-slate-600">Depot Longitude</label>
              <input
                type="text"
                value={depotLon}
                onChange={(e) => setDepotLon(e.target.value)}
                placeholder="77.2197"
                className="text-input text-xs"
                required
              />
            </div>

            <div className="vrp-input-col w-36">
              <label className="text-xs font-semibold text-slate-600">Fleet Trucks</label>
              <select
                value={numTrucks}
                onChange={(e) => setNumTrucks(e.target.value)}
                className="select-input text-xs"
              >
                <option value="1">1 Truck</option>
                <option value="2">2 Trucks</option>
                <option value="3">3 Trucks</option>
                <option value="4">4 Trucks</option>
              </select>
            </div>

            <div className="vrp-action-col">
              <button
                type="submit"
                disabled={isOptimizing}
                className="btn-compute-vrp"
              >
                <Truck size={16} className={isOptimizing ? "spinner" : ""} />
                <span>{isOptimizing ? "Solving VRP..." : "Solve & Draw Routes"}</span>
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Controls & Filter Bar */}
      <div className="admin-controls-card">
        <div className="flex items-center gap-3 flex-wrap">
          <div className="view-toggle-group">
            <button
              className={`toggle-btn ${viewMode === "map" ? "active" : ""}`}
              onClick={() => setViewMode("map")}
            >
              <Map size={18} />
              <span>Map View (Leaflet)</span>
            </button>
            <button
              className={`toggle-btn ${viewMode === "table" ? "active" : ""}`}
              onClick={() => setViewMode("table")}
            >
              <List size={18} />
              <span>Table View</span>
            </button>
          </div>

          {/* Module 4: Fraud Review Tabs */}
          <div className="view-toggle-group">
            <button
              className={`toggle-btn ${activeTab === "all" ? "active" : ""}`}
              onClick={() => setActiveTab("all")}
            >
              <span>All Reports ({reports.length})</span>
            </button>
            <button
              className={`toggle-btn ${activeTab === "review" ? "active-review" : ""}`}
              onClick={() => {
                setActiveTab("review");
                setViewMode("table"); // Best to inspect review items in table
              }}
              title="Module 4: Near-duplicate / Borderline fraud cases (Score 30-59)"
            >
              <AlertCircle size={15} className={reviewCount > 0 ? "text-amber-500" : ""} />
              <span>Needs Review ({reviewCount})</span>
            </button>
            <button
              className={`toggle-btn ${activeTab === "accepted" ? "active" : ""}`}
              onClick={() => setActiveTab("accepted")}
            >
              <span>Verified Clean ({reports.filter(r => r.fraud_decision === "ACCEPT").length})</span>
            </button>
          </div>
        </div>

        <div className="filters-group">
          <div className="filter-select-wrap">
            <label>Status:</label>
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="select-input"
            >
              <option value="all">All Statuses ({reports.length})</option>
              <option value="pending">Pending ({pending})</option>
              <option value="inprogress">In Progress ({inProgress})</option>
              <option value="cleaned">Cleaned ({cleaned})</option>
            </select>
          </div>

          <div className="filter-select-wrap">
            <label>AI Severity:</label>
            <select
              value={severityFilter}
              onChange={(e) => setSeverityFilter(e.target.value)}
              className="select-input"
            >
              <option value="all">All Severities</option>
              <option value="large_dump">Large Dump</option>
              <option value="medium">Medium</option>
              <option value="small_litter">Small Litter</option>
              <option value="not_garbage">Not Garbage</option>
            </select>
          </div>
        </div>
      </div>

      {/* Main View Area: Map or Table */}
      {viewMode === "map" ? (
        <div className="admin-map-card">
          <div className="map-card-header">
            <div>
              <h3>Geospatial Hotspots Across Delhi NCR</h3>
              <span className="text-sm text-slate-500">
                {showHotspots
                  ? `Displaying ${hotspotsData.length} DBSCAN Hotspots with Time-Series Risk Forecasting`
                  : routesData
                  ? `Optimized dispatch for ${routesData.num_trucks} trucks across ${routesData.total_unresolved_reports} pickup points`
                  : `Showing ${filteredReports.length} reports mapped with OpenStreetMap`}
              </span>
            </div>
            {routesData && (
              <div className="fleet-distance-tag">
                <Gauge size={15} />
                <span>Total Fleet: {routesData.total_fleet_distance_km} km</span>
              </div>
            )}
          </div>
          <MapView
            reports={filteredReports}
            onSelectReport={(report) => setSelectedReport(report)}
            routesData={routesData}
            hotspotsData={showHotspots ? hotspotsData : null}
            focusLocation={focusLocation}
          />
        </div>
      ) : (
        <div className="admin-table-card">
          <div className="table-responsive">
            <table className="admin-table">
              <thead>
                <tr>
                  <th>Photo</th>
                  <th>ID</th>
                  <th>Location (Lat, Lng)</th>
                  <th>Date & Time</th>
                  <th>AI Severity</th>
                  <th>AI Verification</th>
                  <th>Fraud & Duplicate (Mod 4)</th>
                  <th>Remediation</th>
                  <th>Reporter</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {filteredReports.length === 0 ? (
                  <tr>
                    <td colSpan={10} className="text-center py-8 text-slate-500">
                      No reports match the selected filters.
                    </td>
                  </tr>
                ) : (
                  filteredReports.map((report) => {
                    const isProcessing = processingIds.has(report.id);
                    return (
                      <tr key={report.id} className="table-row">
                        <td className="w-16">
                          <img
                            src={getPhotoUrl(report.photo_path)}
                            alt="Thumbnail"
                            className="table-photo-thumb"
                            onClick={() => setSelectedReport(report)}
                          />
                        </td>
                        <td className="font-semibold text-slate-700">#{report.id}</td>
                        <td>
                          <div className="table-coord-cell">
                            <span>{report.latitude.toFixed(4)}, {report.longitude.toFixed(4)}</span>
                            {report.description && (
                              <span className="table-desc-preview" title={report.description}>
                                {report.description.slice(0, 36)}...
                              </span>
                            )}
                          </div>
                        </td>
                        <td className="text-sm text-slate-600">
                          {new Date(report.created_at).toLocaleDateString()}{" "}
                          <span className="text-xs text-slate-400">
                            {new Date(report.created_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
                          </span>
                        </td>
                        <td>
                          <span className={`severity-tag ${getSeverityClass(report.severity)}`}>
                            {formatSeverity(report.severity)}
                          </span>
                        </td>
                        <td>
                          <VerificationBadge
                            isVerified={report.is_verified}
                            confidence={report.confidence}
                            isProcessing={isProcessing}
                            size="sm"
                          />
                        </td>
                        {/* Module 4 Fraud & Duplicate Column */}
                        <td>
                          <FraudBadge
                            score={report.fraud_score}
                            decision={report.fraud_decision}
                            flags={report.fraud_flags}
                            reporterCount={report.reporter_count}
                            mergedIntoReportId={report.merged_into_report_id}
                            size="sm"
                          />
                        </td>
                        <td>
                          <StatusBadge status={report.status} size="sm" />
                        </td>
                        <td className="text-sm text-slate-600">
                          {report.user_name || "Citizen"}
                        </td>
                        <td>
                          <div className="table-action-stack">
                            <select
                              value={report.status}
                              onChange={(e) => handleUpdateStatus(report.id, e.target.value)}
                              className="table-status-select"
                            >
                              <option value="Pending">Pending</option>
                              <option value="In Progress">In Progress</option>
                              <option value="Cleaned">Cleaned</option>
                            </select>
                            <button
                              type="button"
                              className="btn-table-verify"
                              disabled={isProcessing}
                              onClick={() => handleVerifyReport(report.id)}
                              title="Re-run AI verification model"
                            >
                              <Wand2 size={12} className={isProcessing ? "spinner" : ""} />
                              <span>{isProcessing ? "Verifying..." : "Verify AI"}</span>
                            </button>
                          </div>
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* MODULE 3: Small Panel Listing Hotspots Sorted by Risk */}
      {showHotspots && (
        <div className="hotspots-panel mt-8">
          <div className="section-title-row mb-4">
            <div>
              <div className="flex items-center gap-2">
                <Flame size={20} className="text-rose-500" />
                <h2>Predictive Waste Hotspots (Module 3 — AI Risk Forecast)</h2>
              </div>
              <p className="text-sm text-slate-500">
                Spatial DBSCAN clustering with Exponential Smoothing forecasting. Predicts accumulation pressure for proactive municipal dispatch.
              </p>
            </div>
            {hotspotNotice && (
              <span className="text-xs px-2.5 py-1 bg-amber-50 text-amber-700 border border-amber-200 rounded-full font-medium">
                {hotspotNotice}
              </span>
            )}
          </div>

          <div className="hotspots-list-grid">
            {hotspotsData.length === 0 ? (
              <div className="text-center py-8 text-sm text-slate-500 bg-white border border-slate-200 rounded-lg">
                No active hotspots detected. Click "Predict Hotspots (AI)" to calculate.
              </div>
            ) : (
              hotspotsData.map((hotspot) => {
                const isHigh = hotspot.risk === "High";
                const isMedium = hotspot.risk === "Medium";
                return (
                  <div
                    key={hotspot.cluster_id}
                    className={`hotspot-summary-card ${isHigh ? "card-risk-high" : isMedium ? "card-risk-med" : "card-risk-low"}`}
                  >
                    <div className="hotspot-card-top">
                      <div className="hotspot-area-title">
                        <MapPin size={16} className={isHigh ? "text-red-500" : isMedium ? "text-orange-500" : "text-emerald-500"} />
                        <span>Area near [{hotspot.centroid_lat.toFixed(4)}, {hotspot.centroid_lon.toFixed(4)}]</span>
                      </div>
                      <span className={`risk-pill ${isHigh ? "risk-high" : isMedium ? "risk-med" : "risk-low"}`}>
                        {hotspot.risk} Risk
                      </span>
                    </div>

                    <div className="hotspot-card-body">
                      <div className="hotspot-stat-highlight">
                        <strong className={isHigh ? "text-red-600" : isMedium ? "text-orange-600" : "text-emerald-600"}>
                          {hotspot.predicted_next_7_days} reports predicted
                        </strong>
                        <span className="text-xs text-slate-500">in next 7 days</span>
                      </div>

                      <div className="hotspot-meta-details">
                        <div className="meta-item">
                          <span className="text-xs text-slate-400">Historical Reports:</span>
                          <span className="text-xs font-semibold text-slate-700">{hotspot.report_count}</span>
                        </div>
                        <div className="meta-item">
                          <span className="text-xs text-slate-400">Trend:</span>
                          <span className="text-xs font-semibold capitalize text-slate-700">
                            {hotspot.trend === "increasing" ? "↗ Increasing" : "→ Stable"}
                          </span>
                        </div>
                        <div className="meta-item">
                          <span className="text-xs text-slate-400">Dominant Waste:</span>
                          <span className="text-xs font-semibold capitalize text-slate-700">
                            {formatSeverity(hotspot.dominant_severity)}
                          </span>
                        </div>
                      </div>
                    </div>

                    <div className="hotspot-card-footer">
                      <button
                        type="button"
                        onClick={() => handleFocusHotspot(hotspot)}
                        className="btn-focus-hotspot"
                        title="Pan Leaflet map to this hotspot zone"
                      >
                        <Target size={14} />
                        <span>Focus on Map</span>
                      </button>
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </div>
      )}

      {/* MODULE 2: Optimized Truck Itinerary Cards Displayed Below Map */}
      {routesData && (
        <div className="routes-results-section mt-8">
          <div className="section-title-row mb-4">
            <div>
              <h2>Optimized Vehicle Dispatch Schedules</h2>
              <p className="text-sm text-slate-500">
                Turn-by-turn waste collection sequences calculated using Google OR-Tools Path Cheapest Arc heuristic
              </p>
            </div>
            <div className="depot-pill">
              <MapPin size={15} />
              <span>Depot: {routesData.depot.latitude.toFixed(4)}, {routesData.depot.longitude.toFixed(4)}</span>
            </div>
          </div>

          <div className="truck-routes-grid">
            {Object.entries(routesData.routes || {}).map(([truckKey, truckRoute], idx) => {
              const theme = TRUCK_THEMES[idx % TRUCK_THEMES.length];
              return (
                <div key={truckKey} className={`truck-card ${theme.border}`}>
                  <div className={`truck-card-header ${theme.headerBg}`}>
                    <div className="flex items-center gap-2">
                      <Truck size={20} className={theme.text} />
                      <h4 className="font-bold text-slate-800 capitalize">
                        {truckKey.replace("_", " ")}
                      </h4>
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-semibold px-2 py-1 bg-white rounded shadow-sm">
                        {truckRoute.stop_count} Pickups
                      </span>
                      <span className="text-xs font-bold text-slate-700 px-2 py-1 bg-white rounded shadow-sm">
                        {truckRoute.estimated_distance_km} km
                      </span>
                    </div>
                  </div>

                  <div className="truck-stops-list">
                    {truckRoute.stops.length === 0 ? (
                      <div className="text-center py-6 text-sm text-slate-400">
                        No stops allocated to this truck.
                      </div>
                    ) : (
                      truckRoute.stops.map((stop) => (
                        <div
                          key={stop.report_id}
                          className="truck-stop-item"
                          onClick={() => {
                            const fullReport = reports.find((r) => r.id === stop.report_id);
                            if (fullReport) setSelectedReport(fullReport);
                          }}
                        >
                          <div className="stop-num-circle">
                            #{stop.stop_number}
                          </div>

                          <div className="stop-thumb-wrap">
                            <img
                              src={getPhotoUrl(stop.photo_path)}
                              alt="Waste"
                              className="stop-thumb"
                            />
                          </div>

                          <div className="stop-details">
                            <div className="flex items-center justify-between">
                              <span className="font-bold text-xs text-slate-800">
                                Report #{stop.report_id}
                              </span>
                              <span className={`severity-tag ${getSeverityClass(stop.severity)} text-xs`}>
                                {formatSeverity(stop.severity)}
                              </span>
                            </div>
                            <p className="stop-desc text-xs text-slate-600">
                              {stop.description}
                            </p>
                            <div className="stop-leg-meta">
                              <span>📍 {stop.latitude.toFixed(4)}, {stop.longitude.toFixed(4)}</span>
                              <span className="leg-dist-badge">+{stop.leg_distance_km} km leg</span>
                            </div>
                          </div>

                          <ChevronRight size={16} className="text-slate-300 ml-auto flex-shrink-0" />
                        </div>
                      ))
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {selectedReport && (
        <ReportModal
          report={selectedReport}
          onClose={() => setSelectedReport(null)}
          onUpdateStatus={handleUpdateStatus}
          onVerifyReport={handleVerifyReport}
          isStaff={true}
        />
      )}
    </div>
  );
}
