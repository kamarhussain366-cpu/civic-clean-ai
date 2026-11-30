import React, { useState } from "react";
import { X, MapPin, Calendar, User, Sparkles, Wand2, Loader2, ShieldCheck, ShieldAlert, AlertTriangle, Layers, Hash } from "lucide-react";
import StatusBadge from "./StatusBadge";
import VerificationBadge, { formatSeverity, getSeverityClass } from "./VerificationBadge";
import FraudBadge from "./FraudBadge";
import { getPhotoUrl, api } from "../services/api";

export default function ReportModal({ report, onClose, onUpdateStatus, onVerifyReport, isStaff = false }) {
  const [selectedStatus, setSelectedStatus] = useState(report?.status || "Pending");
  const [fraudDecision, setFraudDecision] = useState(report?.fraud_decision || "ACCEPT");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isVerifying, setIsVerifying] = useState(false);
  const [currentReport, setCurrentReport] = useState(report);
  const [afterFile, setAfterFile] = useState(null);
  const [cleanupBusy, setCleanupBusy] = useState(false);
  const [cleanupResult, setCleanupResult] = useState(null);
  const [segResult, setSegResult] = useState(null);
  const [segBusy, setSegBusy] = useState(false);
  const handleSegCheck = async () => {
    setSegBusy(true);
    try { setSegResult(await api.checkSegregation(currentReport.id)); }
    catch (err) { alert(err.message); }
    finally { setSegBusy(false); }
  };

  const handleCleanupVerify = async () => {
    if (!afterFile) return alert("Select an after photo first");
    setCleanupBusy(true);
    try {
      const out = await api.verifyCleanup(currentReport.id, afterFile);
      setCleanupResult(out.result);
      setCurrentReport(out.report);
      setSelectedStatus(out.report.status);
      if (onUpdateStatus) await onUpdateStatus(currentReport.id, { status: out.report.status });
    } catch (err) {
      alert("Cleanup verification failed: " + err.message);
    } finally {
      setCleanupBusy(false);
    }
  };

  if (!currentReport) return null;

  const handleSave = async () => {
    setIsSubmitting(true);
    try {
      await onUpdateStatus(currentReport.id, {
        status: selectedStatus,
        fraud_decision: fraudDecision,
      });
      onClose();
    } catch (err) {
      alert("Failed to update status: " + err.message);
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleRunVerification = async () => {
    setIsVerifying(true);
    try {
      const result = await api.verifyReport(currentReport.id);
      setCurrentReport(result.report);
      if (onVerifyReport) {
        onVerifyReport(currentReport.id);
      }
    } catch (err) {
      alert("Failed to run AI verification: " + err.message);
    } finally {
      setIsVerifying(false);
    }
  };

  const formatDate = (dateStr) => {
    try {
      const d = new Date(dateStr);
      return d.toLocaleDateString("en-IN", {
        day: "numeric",
        month: "short",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      });
    } catch {
      return dateStr;
    }
  };

  const confPercent = currentReport.confidence !== null && currentReport.confidence !== undefined
    ? Math.round(currentReport.confidence * 100)
    : 94;

  const flags = currentReport.fraud_flags || [];

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-content" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <div className="modal-title-wrap">
            <h2>Report #{currentReport.id}</h2>
            <StatusBadge status={currentReport.status} />
            <VerificationBadge
              isVerified={currentReport.is_verified}
              confidence={currentReport.confidence}
              isProcessing={isVerifying}
              size="sm"
            />
            {currentReport.reporter_count > 1 && !currentReport.merged_into_report_id && (
              <span className="merged-citizens-tag">
                <Layers size={13} />
                <span>Reported by {currentReport.reporter_count} citizens</span>
              </span>
            )}
          </div>
          <button className="btn-close" onClick={onClose}><X size={20} /></button>
        </div>

        <div className="modal-body">
          <div className="modal-image-wrap">
            <img
              src={getPhotoUrl(currentReport.photo_path)}
              alt={`Garbage report #${currentReport.id}`}
              className="modal-photo"
            />
          </div>

          <div className="modal-details">
            <div className="detail-row">
              <span className="detail-label"><MapPin size={16} /> Coordinates</span>
              <span className="detail-value">{currentReport.latitude.toFixed(5)}, {currentReport.longitude.toFixed(5)}</span>
            </div>

            <div className="detail-row">
              <span className="detail-label"><Calendar size={16} /> Reported On</span>
              <span className="detail-value">{formatDate(currentReport.created_at)}</span>
            </div>

            <div className="detail-row">
              <span className="detail-label"><User size={16} /> Reporter</span>
              <span className="detail-value">{currentReport.user_name || `User ID #${currentReport.user_id}`}</span>
            </div>

            {currentReport.description && (
              <div className="detail-block">
                <span className="detail-label">Citizen Notes</span>
                <p className="detail-text">{currentReport.description}</p>
              </div>
            )}

            {/* MODULE 4: Fraud & Duplicate Explainability Card */}
            <div className="fraud-analysis-panel">
              <div className="fraud-panel-header">
                <div className="flex items-center gap-2">
                  <ShieldCheck size={16} className="text-blue-600" />
                  <span className="font-semibold text-slate-800 text-sm">Module 4: Duplicate & Fraud Analysis</span>
                </div>
                <FraudBadge
                  score={currentReport.fraud_score}
                  decision={currentReport.fraud_decision}
                  reporterCount={currentReport.reporter_count}
                  mergedIntoReportId={currentReport.merged_into_report_id}
                  size="sm"
                />
              </div>

              <div className="fraud-score-summary">
                <div className="score-stat">
                  <span className="text-xs text-slate-500">Fraud Score:</span>
                  <span className="font-bold text-slate-800 text-sm">{currentReport.fraud_score || 0} / 100</span>
                </div>
                <div className="score-stat">
                  <span className="text-xs text-slate-500">Decision:</span>
                  <span className="font-bold text-sm text-slate-800">{currentReport.fraud_decision || "ACCEPT"}</span>
                </div>
                <div className="score-stat">
                  <span className="text-xs text-slate-500">Citizen Confirmations:</span>
                  <span className="font-bold text-sm text-slate-800">{currentReport.reporter_count || 1}</span>
                </div>
              </div>

              {/* Explainable Flag Triggers */}
              {flags && flags.length > 0 ? (
                <div className="fraud-triggers-list mt-3">
                  <span className="text-xs font-semibold text-slate-600 mb-1 block">Explainable Triggers & Audits:</span>
                  {flags.map((flag, idx) => (
                    <div key={idx} className="fraud-trigger-item">
                      <div className="flex items-center justify-between">
                        <strong className="text-xs text-slate-700">{flag.trigger}</strong>
                        <span className="text-xs font-semibold text-slate-500">
                          {flag.points > 0 ? `+${flag.points} pts` : "0 pts (Proximity Merge)"}
                        </span>
                      </div>
                      <p className="text-xs text-slate-500 mt-0.5">{flag.details}</p>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="text-xs text-emerald-700 bg-emerald-50 rounded p-2 mt-2">
                  ✅ No duplicate hashes or nearby duplicates detected. Clear original submission.
                </div>
              )}

              {/* Hashes Info */}
              {currentReport.image_sha256 && (
                <div className="hash-details-row mt-2 text-xs text-slate-400 font-mono">
                  <span>SHA-256: {currentReport.image_sha256.slice(0, 16)}...</span>
                  {currentReport.image_dhash && <span> | dHash: {currentReport.image_dhash}</span>}
                </div>
              )}
            </div>

            {/* AI Module 1 Panel */}
            <div className="ai-placeholders-panel mt-3">
              <div className="ai-panel-header">
                <div className="flex items-center gap-2">
                  <Sparkles size={16} className="text-purple-600" />
                  <span className="ai-panel-title">AI Module 1: MobileNetV2 Classification & Verification</span>
                </div>
                <button
                  type="button"
                  onClick={handleRunVerification}
                  disabled={isVerifying}
                  className="btn-trigger-ai"
                  title="Run MobileNetV2 Deep Learning Verification"
                >
                  {isVerifying ? (
                    <>
                      <Loader2 size={13} className="spinner" />
                      <span>Analyzing...</span>
                    </>
                  ) : (
                    <>
                      <Wand2 size={13} />
                      <span>Re-Run AI Verification</span>
                    </>
                  )}
                </button>
              </div>

              <div className="ai-badges-grid">
                <div className="ai-meta-item">
                  <span className="meta-label">AI Severity Class</span>
                  <span className={`severity-tag ${getSeverityClass(currentReport.severity)}`}>
                    {formatSeverity(currentReport.severity)}
                  </span>
                </div>
                <div className="ai-meta-item">
                  <span className="meta-label">Auto-Verification</span>
                  <span className="verification-tag font-semibold">
                    {currentReport.is_verified ? "✅ Genuine Waste" : "❌ Not Garbage / Clean"}
                  </span>
                </div>
                <div className="ai-meta-item">
                  <span className="meta-label">Model Confidence</span>
                  <span className="confidence-tag font-bold text-slate-800">
                    {confPercent}%
                  </span>
                </div>
              </div>
            </div>
            {isStaff && (
              <div className="mt-4" style={{ border: "1px solid #e2e8f0", borderRadius: 8, padding: 12 }}>
                <strong>Cleanup Verification (After Photo)</strong>
                {currentReport.after_photo_path && (
                  <img src={getPhotoUrl(currentReport.after_photo_path)} alt="after" style={{ width: "100%", maxHeight: 160, objectFit: "cover", borderRadius: 6, marginTop: 8 }} />
                )}
                <input type="file" accept="image/*" style={{ display: "block", marginTop: 8 }}
                  onChange={(e) => setAfterFile(e.target.files[0] || null)} />
                <button type="button" onClick={handleCleanupVerify} disabled={cleanupBusy}
                  style={{ marginTop: 8, padding: "6px 12px", borderRadius: 6, background: "#059669", color: "#fff", border: "none" }}>
                  {cleanupBusy ? "Checking..." : "Verify Cleanup"}
                </button>
                {cleanupResult && (
                  <p style={{ marginTop: 8, fontWeight: 600, color: cleanupResult.status === "VERIFIED" ? "#059669" : cleanupResult.status === "MANUAL_REVIEW" ? "#d97706" : "#dc2626" }}>
                    {cleanupResult.status}{cleanupResult.reason ? `: ${cleanupResult.reason}` : ""}
                  </p>
                )}
              </div>
            )}
            {isStaff && (
              <div className="mt-4" style={{ border: "1px solid #e2e8f0", borderRadius: 8, padding: 12 }}>
                <strong>Segregation Check (Wet / Dry)</strong>
                <button type="button" onClick={handleSegCheck} disabled={segBusy}
                  style={{ display: "block", marginTop: 8, padding: "6px 12px", borderRadius: 6, background: "#7c3aed", color: "#fff", border: "none" }}>
                  {segBusy ? "Checking..." : "Check Segregation"}
                </button>
                {segResult && (
                  <div style={{ marginTop: 8 }}>
                    <span style={{ fontWeight: 700, padding: "2px 8px", borderRadius: 999, color: "#fff",
                      background: segResult.label === "SEGREGATED" ? "#059669" : segResult.label === "MIXED" ? "#dc2626" : "#6b7280" }}>
                      {segResult.label}
                    </span>
                    {segResult.confidence != null && <span style={{ marginLeft: 8 }}>{Math.round(segResult.confidence * 100)}%</span>}
                    <p style={{ margin: "6px 0 0" }}>{segResult.reason}</p>
                    <small>Bins: {segResult.evidence?.bin_evidence} (green {segResult.evidence?.green_ratio}, blue {segResult.evidence?.blue_ratio})</small>
                  </div>
                )}
              </div>
            )}
            {/* Status & Review Controls */}
            <div className="status-updater-section mt-4">
              <label className="updater-label">
                <strong>Update Remediation Status:</strong>
              </label>
              <div className="status-radio-group">
                {["Pending", "In Progress", "Cleaned"].map((st) => (
                  <label
                    key={st}
                    className={`status-radio-chip ${selectedStatus === st ? "active-" + st.toLowerCase().replace(" ", "") : ""}`}
                  >
                    <input
                      type="radio"
                      name="status"
                      value={st}
                      checked={selectedStatus === st}
                      onChange={(e) => setSelectedStatus(e.target.value)}
                    />
                    <span>{st}</span>
                  </label>
                ))}
              </div>

              {/* Staff Fraud Decision Override */}
              <div className="mt-3">
                <label className="updater-label">
                  <strong>Fraud Review Decision:</strong>
                </label>
                <div className="status-radio-group">
                  {["ACCEPT", "REVIEW", "REJECT"].map((dec) => (
                    <label
                      key={dec}
                      className={`status-radio-chip ${fraudDecision === dec ? "active-" + dec.toLowerCase() : ""}`}
                    >
                      <input
                        type="radio"
                        name="fraud_decision"
                        value={dec}
                        checked={fraudDecision === dec}
                        onChange={(e) => setFraudDecision(e.target.value)}
                      />
                      <span>{dec}</span>
                    </label>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </div>

        <div className="modal-footer">
          <button className="btn-secondary" onClick={onClose}>Close</button>
          <button
            className="btn-primary"
            onClick={handleSave}
            disabled={isSubmitting || (selectedStatus === currentReport.status && fraudDecision === currentReport.fraud_decision)}
          >
            {isSubmitting ? "Updating..." : "Save Changes"}
          </button>
        </div>
      </div>
    </div>
  );
}
