import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { PlusCircle, MapPin, Calendar, AlertCircle, FileText, Sparkles, RefreshCw, Layers } from "lucide-react";
import { api, getPhotoUrl } from "../services/api";
import StatusBadge from "../components/StatusBadge";
import VerificationBadge, { formatSeverity, getSeverityClass } from "../components/VerificationBadge";
import ReportModal from "../components/ReportModal";
import ReputationCard from "../components/ReputationCard";
import CleanupInvitations from "../components/CleanupInvitations";

export default function MyReports({ currentUser }) {
  const [reports, setReports] = useState([]);
  const [loading, setLoading] = useState(true);
  const [filterStatus, setFilterStatus] = useState("all");
  const [selectedReport, setSelectedReport] = useState(null);
  const [processingIds, setProcessingIds] = useState(new Set());

  const activeUserId = currentUser ? currentUser.id : 1; // Default demo citizen Rahul Sharma (id:1)

  const fetchReports = () => {
    setLoading(true);
    api.getUserReports(activeUserId)
      .then((data) => setReports(data))
      .catch((err) => console.error("Error fetching user reports:", err))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    fetchReports();
  }, [activeUserId]);

  const handleVerifyReport = async (e, reportId) => {
    e.stopPropagation();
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

  const filteredReports = reports.filter((r) => {
    if (filterStatus === "all") return true;
    return r.status.toLowerCase().replace(" ", "") === filterStatus.toLowerCase().replace(" ", "");
  });

  const handleStatusUpdate = async (reportId, newStatus) => {
    await api.updateReport(reportId, { status: newStatus });
    fetchReports();
  };

  return (
    <div className="page-container">
      <ReputationCard userId={activeUserId} />
      <CleanupInvitations userId={activeUserId} />
      <div className="page-header">
        <div>
          <h1>My Submitted Reports</h1>
          <p className="page-sub">
            Track real-time remediation status and AI verification for your submitted civic reports
          </p>
        </div>
        <Link to="/report" className="btn-primary">
          <PlusCircle size={18} />
          <span>New Report</span>
        </Link>
      </div>

      {!currentUser && (
        <div className="info-banner">
          <Sparkles size={18} />
          <span>
            Viewing demo reports for <strong>Rahul Sharma (Demo Citizen)</strong>.{" "}
            <Link to="/login" className="underline font-semibold">Log in to your account</Link> to switch profiles.
          </span>
        </div>
      )}

      {/* Filter Tabs */}
      <div className="filter-tabs">
        {[
          { key: "all", label: "All Reports", count: reports.length },
          { key: "pending", label: "Pending", count: reports.filter((r) => r.status === "Pending").length },
          { key: "inprogress", label: "In Progress", count: reports.filter((r) => r.status === "In Progress").length },
          { key: "cleaned", label: "Cleaned", count: reports.filter((r) => r.status === "Cleaned").length },
        ].map((tab) => (
          <button
            key={tab.key}
            className={`filter-tab ${filterStatus === tab.key ? "active" : ""}`}
            onClick={() => setFilterStatus(tab.key)}
          >
            <span>{tab.label}</span>
            <span className="tab-counter">{tab.count}</span>
          </button>
        ))}
      </div>

      {loading ? (
        <div className="loading-state">Loading your reports...</div>
      ) : filteredReports.length === 0 ? (
        <div className="empty-state">
          <div className="empty-icon"><FileText size={42} /></div>
          <h3>No reports found</h3>
          <p>You haven't submitted any reports matching this status yet.</p>
          <Link to="/report" className="btn-primary mt-4">
            <PlusCircle size={18} />
            <span>Submit Your First Report</span>
          </Link>
        </div>
      ) : (
        <div className="my-reports-list">
          {filteredReports.map((report) => {
            const isProcessing = processingIds.has(report.id);
            return (
              <div
                key={report.id}
                className="my-report-item"
                onClick={() => setSelectedReport(report)}
              >
                <div className="item-thumbnail-wrap">
                  <img
                    src={getPhotoUrl(report.photo_path)}
                    alt="Garbage report"
                    className="item-thumbnail"
                  />
                </div>

                <div className="item-info">
                  <div className="item-top-row">
                    <div className="item-id-badge">Report #{report.id}</div>
                    <StatusBadge status={report.status} />
                    <VerificationBadge
                      isVerified={report.is_verified}
                      confidence={report.confidence}
                      isProcessing={isProcessing}
                      size="sm"
                    />
                    {report.reporter_count > 1 && !report.merged_into_report_id && (
                      <span className="merged-citizens-tag" title="Merged with reports from co-citizens">
                        <Layers size={12} />
                        <span>{report.reporter_count} Citizens</span>
                      </span>
                    )}
                  </div>

                  <p className="item-desc">
                    {report.description || "No text description provided"}
                  </p>

                  <div className="item-meta-row">
                    <div className="meta-cell">
                      <MapPin size={14} />
                      <span>{report.latitude.toFixed(4)}, {report.longitude.toFixed(4)}</span>
                    </div>
                    <div className="meta-cell">
                      <Calendar size={14} />
                      <span>{new Date(report.created_at).toLocaleDateString()}</span>
                    </div>
                    <div className="meta-cell">
                      <span className="text-muted">AI Severity:</span>
                      <span className={`severity-tag ${getSeverityClass(report.severity)}`}>
                        {formatSeverity(report.severity)}
                      </span>
                    </div>
                  </div>
                </div>

                <div className="item-action">
                  <button
                    type="button"
                    className="btn-reverify-sm"
                    title="Run AI MobileNetV2 auto-verification"
                    disabled={isProcessing}
                    onClick={(e) => handleVerifyReport(e, report.id)}
                  >
                    <RefreshCw size={13} className={isProcessing ? "spinner" : ""} />
                    <span>{isProcessing ? "Processing..." : "Re-Verify"}</span>
                  </button>
                  <button className="btn-view-details">
                    Details
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {selectedReport && (
        <ReportModal
          report={selectedReport}
          onClose={() => setSelectedReport(null)}
          onUpdateStatus={handleStatusUpdate}
          onVerifyReport={(reportId) => handleVerifyReport({ stopPropagation: () => {} }, reportId)}
        />
      )}
    </div>
  );
}
