const API_BASE = "http://localhost:8000";

export const getPhotoUrl = (photoPath) => {
  if (!photoPath) return "";
  if (photoPath.startsWith("http://") || photoPath.startsWith("https://")) {
    return photoPath;
  }
  return `${API_BASE}${photoPath.startsWith("/") ? "" : "/"}${photoPath}`;
};

export const api = {
  async signup(data) {
    const res = await fetch(`${API_BASE}/api/auth/signup`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: "Signup failed" }));
      throw new Error(err.detail || "Signup failed");
    }
    return res.json();
  },

  async login(credentials) {
    const res = await fetch(`${API_BASE}/api/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(credentials),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: "Login failed" }));
      throw new Error(err.detail || "Login failed");
    }
    return res.json();
  },

  async getAllReports(options = {}) {
    const params = new URLSearchParams();
    if (typeof options === "boolean") {
      params.append("include_synthetic", options);
    } else {
      if (options.includeSynthetic) params.append("include_synthetic", "true");
      if (options.includeRejected) params.append("include_rejected", "true");
      if (options.includeMerged) params.append("include_merged", "true");
      if (options.reviewOnly) params.append("review_only", "true");
    }
    const res = await fetch(`${API_BASE}/api/reports?${params.toString()}`);
    if (!res.ok) throw new Error("Failed to fetch reports");
    return res.json();
  },

  async getUserReports(userId) {
    const res = await fetch(`${API_BASE}/api/reports/user/${userId}`);
    if (!res.ok) throw new Error("Failed to fetch user reports");
    return res.json();
  },

  async submitReport(formData) {
    const res = await fetch(`${API_BASE}/api/reports`, {
      method: "POST",
      body: formData,
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: "Failed to submit report" }));
      throw new Error(err.detail || "Failed to submit report");
    }
    return res.json();
  },

  async updateReport(reportId, payload) {
    const res = await fetch(`${API_BASE}/api/reports/${reportId}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: "Failed to update report" }));
      throw new Error(err.detail || "Failed to update report");
    }
    return res.json();
  },

  async verifyReport(reportId) {
    const res = await fetch(`${API_BASE}/api/reports/${reportId}/verify`, {
      method: "POST",
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: "Failed to verify report" }));
      throw new Error(err.detail || "Failed to verify report");
    }
    return res.json();
  },
  async verifyCleanup(reportId, file, lat, lon) {
    const formData = new FormData();
    formData.append("after_photo", file);
    if (lat != null) formData.append("lat", lat);
    if (lon != null) formData.append("lon", lon);
    const res = await fetch(`${API_BASE}/api/reports/${reportId}/verify-cleanup`, { method: "POST", body: formData });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: "Cleanup verification failed" }));
      throw new Error(err.detail || "Cleanup verification failed");
    }
    return res.json();
  },
  async getReputation(userId) {
    const res = await fetch(`${API_BASE}/api/reputation/${userId}`);
    if (!res.ok) throw new Error("Failed to load reputation");
    return res.json();
  },
  async getLeaderboard(limit = 10) {
    const res = await fetch(`${API_BASE}/api/reputation/leaderboard?limit=${limit}`);
    if (!res.ok) throw new Error("Failed to load leaderboard");
    return res.json();
  },
  async checkSegregation(reportId) {
    const res = await fetch(`${API_BASE}/api/reports/${reportId}/segregation-check`, { method: "POST" });
    if (!res.ok) { const e = await res.json().catch(() => ({})); throw new Error(e.detail || "Segregation check failed"); }
    return res.json();
  },
  async getSegregationSummary() {
    const res = await fetch(`${API_BASE}/api/segregation/summary`);
    if (!res.ok) throw new Error("Failed to load segregation summary");
    return res.json();
  },

  async getAnalytics(path) {
    const res = await fetch(`${API_BASE}/api/analytics/${path}`);
    if (!res.ok) throw new Error("Failed to load analytics");
    return res.json();
  },

  async optimizeRoutes(depotLat, depotLon, numTrucks = 2) {
    const url = `${API_BASE}/api/routes/optimize?depot_lat=${depotLat}&depot_lon=${depotLon}&num_trucks=${numTrucks}`;
    const res = await fetch(url);
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: "Failed to optimize routes" }));
      throw new Error(err.detail || "Failed to optimize routes");
    }
    return res.json();
  },

  async predictHotspots(forceRefresh = false) {
    const url = `${API_BASE}/api/hotspots/predict?force_refresh=${forceRefresh}`;
    const res = await fetch(url);
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: "Failed to predict hotspots" }));
      throw new Error(err.detail || "Failed to predict hotspots");
    }
    return res.json();
  },

  async planCampaigns() {
    const res = await fetch(`${API_BASE}/api/campaigns/plan`, { method: "POST" });
    if (!res.ok) { const e = await res.json().catch(() => ({})); throw new Error(e.detail || "Campaign planning failed"); }
    return res.json();
  },

  async getCampaigns() {
    const res = await fetch(`${API_BASE}/api/campaigns`);
    if (!res.ok) throw new Error("Failed to load campaigns");
    return res.json();
  },

  async getCampaignPlans() {
    const res = await fetch(`${API_BASE}/api/campaigns/plans`);
    if (!res.ok) throw new Error("Failed to load campaign plans");
    return res.json();
  },

  async getCampaignKpis() {
    const res = await fetch(`${API_BASE}/api/campaigns/kpis`);
    if (!res.ok) throw new Error("Failed to load campaign KPIs");
    return res.json();
  },

  async getNotifications(userId) {
    const res = await fetch(`${API_BASE}/api/campaigns/notifications/${userId}`);
    if (!res.ok) throw new Error("Failed to load notifications");
    return res.json();
  },

  async respondNotification(notifId, response) {
    const res = await fetch(`${API_BASE}/api/campaigns/notifications/${notifId}/respond`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ response }),
    });
    if (!res.ok) { const e = await res.json().catch(() => ({})); throw new Error(e.detail || "Failed to respond"); }
    return res.json();
  },
};
