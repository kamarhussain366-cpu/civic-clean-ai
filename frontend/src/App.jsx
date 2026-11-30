import React, { useState } from "react";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import Navbar from "./components/Navbar";
import CitizenHome from "./pages/CitizenHome";
import ReportForm from "./pages/ReportForm";
import MyReports from "./pages/MyReports";
import AdminDashboard from "./pages/AdminDashboard";
import ImpactDashboard from "./pages/ImpactDashboard";
import CampaignPlanner from "./pages/CampaignPlanner";
import Login from "./pages/Login";

export default function App() {
  const [currentUser, setCurrentUser] = useState(() => {
    try {
      const saved = localStorage.getItem("civic_clean_user");
      return saved ? JSON.parse(saved) : null;
    } catch {
      return null;
    }
  });

  const handleLogin = (user) => {
    setCurrentUser(user);
    localStorage.setItem("civic_clean_user", JSON.stringify(user));
  };

  const handleLogout = () => {
    setCurrentUser(null);
    localStorage.removeItem("civic_clean_user");
  };

  return (
    <BrowserRouter>
      <div className="app-layout">
        <Navbar currentUser={currentUser} onLogout={handleLogout} />
        <main className="main-content">
          <Routes>
            <Route path="/" element={<CitizenHome currentUser={currentUser} />} />
            <Route path="/report" element={<ReportForm currentUser={currentUser} />} />
            <Route path="/my-reports" element={<MyReports currentUser={currentUser} />} />
            <Route path="/admin" element={<AdminDashboard currentUser={currentUser} />} />
            <Route path="/impact" element={<ImpactDashboard currentUser={currentUser} />} />
            <Route path="/campaigns" element={<CampaignPlanner currentUser={currentUser} />} />
            <Route path="/login" element={<Login onLoginSuccess={handleLogin} />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </main>
        <footer className="app-footer">
          <div className="footer-content">
            <p>© 2026 Civic Clean AI — Civic Cleanliness & Municipal Waste Management System.</p>
            <p className="footer-sub">Designed for automated civic sanitation dispatch & future AI pipelines.</p>
          </div>
        </footer>
      </div>
    </BrowserRouter>
  );
}