import axios from 'axios';
import toast from 'react-hot-toast';

const TOKEN_KEY = 'forensic_token';
export const API_BASE_URL = 'http://127.0.0.1:5000';

const client = axios.create({
  baseURL: API_BASE_URL,
  timeout: 60000,
  headers: {
    'Content-Type': 'application/json',
  },
});

// ── Request interceptor ────────────────────────────────────────────────────────
// Attach the saved Bearer token to every outgoing request automatically.
client.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem(TOKEN_KEY);
    if (token) {
      config.headers['Authorization'] = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// ── Response interceptor ───────────────────────────────────────────────────────
// Unwrap the data, show error toasts, and redirect to /login on 401.
client.interceptors.response.use(
  (response) => response.data,
  (error) => {
    const status = error.response?.status;
    const message =
      error.response?.data?.message ||
      error.response?.data?.error ||
      error.message ||
      'An unexpected error occurred';

    if (status === 401) {
      // Session expired or invalid – clear stored credentials and redirect
      localStorage.removeItem(TOKEN_KEY);
      localStorage.removeItem('forensic_user');
      // Hard redirect so the React auth state also resets cleanly
      if (window.location.pathname !== '/login') {
        window.location.href = '/login';
      }
      return Promise.reject(error);
    }

    // Suppress 404 toasts for background polling calls
    if (status !== 404) {
      toast.error(message);
    }

    return Promise.reject(error);
  }
);

export const api = {
  // ── Auth ──────────────────────────────────────────────────────────────────
  auth: {
    login: (credentials) => client.post('/api/auth/login', credentials),
    me: () => client.get('/api/auth/me'),
    logout: () => client.post('/api/auth/logout'),
  },

  // ── Investigations ────────────────────────────────────────────────────────
  investigations: {
    getAll: (params) => client.get('/api/investigations/', { params }),
    getOne: (id) => client.get(`/api/investigations/${id}`),
    create: (data) => client.post('/api/investigations/', data),
    update: (id, data) => client.put(`/api/investigations/${id}`, data),
  },

  // ── Evidence ──────────────────────────────────────────────────────────────
  evidence: {
    getAll: (params) => client.get('/api/evidence/', { params }),
    getOne: (id) => client.get(`/api/evidence/${id}`),
    upload: (formData, onProgress) =>
      client.post('/api/evidence/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
        onUploadProgress: (progressEvent) => {
          if (onProgress && progressEvent.total) {
            const percent = Math.round((progressEvent.loaded * 100) / progressEvent.total);
            onProgress(percent);
          }
        },
      }),
    verify: (id) => client.post(`/api/evidence/${id}/verify`),
    downloadUrl: (id) => `${API_BASE_URL}/api/evidence/${id}/download`,
  },

  // ── Recovery ──────────────────────────────────────────────────────────────
  recovery: {
    start: (evidenceFileId) =>
      client.post('/api/recovery/start', { evidence_id: evidenceFileId }),
    getResults: (investigationId, params) =>
      client.get('/api/recovery/results', {
        params: { investigation_id: investigationId, ...params },
      }),
  },

  // ── Extraction ────────────────────────────────────────────────────────────
  extraction: {
    start: (evidenceFileId) =>
      client.post('/api/extraction/start', { evidence_id: evidenceFileId }),
    getResults: (investigationId, params = {}) => {
      const queryParams =
        typeof investigationId === 'object' && investigationId !== null
          ? investigationId
          : { investigation_id: investigationId, ...params };
      return client.get('/api/extraction/results', { params: queryParams });
    },
  },

  // ── Classification ────────────────────────────────────────────────────────
  classification: {
    start: (investigationId, params = {}) => {
      const payload =
        typeof investigationId === 'object' && investigationId !== null
          ? investigationId
          : { investigation_id: investigationId, ...params };
      return client.post('/api/classification/start', payload);
    },
    getResults: (investigationId, params = {}) => {
      const queryParams =
        typeof investigationId === 'object' && investigationId !== null
          ? investigationId
          : { investigation_id: investigationId, ...params };
      return client.get('/api/classification/results', { params: queryParams });
    },
    getSummary: (investigationId) =>
      client.get('/api/classification/summary', { params: { investigation_id: investigationId } }),
  },

  // ── Explainability ────────────────────────────────────────────────────────
  explainability: {
    getExplanation: (messageId) =>
      client.get(`/api/explainability/${messageId}`),
    getOne: (messageId) =>
      client.get(`/api/explainability/${messageId}`),
  },

  // ── Correlation ───────────────────────────────────────────────────────────
  correlation: {
    start: (investigationId, params = {}) => {
      const payload =
        typeof investigationId === 'object' && investigationId !== null
          ? investigationId
          : { investigation_id: investigationId, ...params };
      return client.post('/api/correlation/start', payload);
    },
    getResults: (investigationId, params = {}) => {
      const queryParams =
        typeof investigationId === 'object' && investigationId !== null
          ? investigationId
          : { investigation_id: investigationId, ...params };
      return client.get('/api/correlation/results', { params: queryParams });
    },
    getSummary: (investigationId) =>
      client.get('/api/correlation/summary', { params: { investigation_id: investigationId } }),
  },

  // ── Timeline ──────────────────────────────────────────────────────────────
  timeline: {
    getAll: (params) => client.get('/api/timeline/', { params }),
    getByInvestigation: (investigationId, params) =>
      client.get(`/api/timeline/${investigationId}`, { params }),
    createEvent: (data) => client.post('/api/timeline/', data),
  },

  // ── Activity Findings ─────────────────────────────────────────────────────
  activityFindings: {
    getAll: (params) => client.get('/api/activity/', { params }),
  },

  // ── Explainability ────────────────────────────────────────────────────────
  explainability: {
    getAll: (params) => client.get('/api/explainability/', { params }),
    getOne: (messageId) => client.get(`/api/explainability/${messageId}`),
  },

  // ── Dashboard ─────────────────────────────────────────────────────────────
  dashboard: {
    getSummary: (investigationId) =>
      client.get('/api/dashboard/summary', {
        params: investigationId ? { investigation_id: investigationId } : {},
      }),
  },

  // ── Reports ───────────────────────────────────────────────────────────────
  reports: {
    getInvestigations: () => client.get('/api/reports/investigations'),
    preview: (investigationId, params) =>
      client.get(`/api/reports/preview/${investigationId}`, { params }),
    generate: (data) => client.post('/api/reports/generate', data),
    getAll: (params) => client.get('/api/reports/', { params }),
    getHistory: (investigationId) => client.get(`/api/reports/history/${investigationId}`),
    getOne: (reportId) => client.get(`/api/reports/${reportId}`),
    verify: (reportId) => client.post(`/api/reports/${reportId}/verify`),
    download: async (reportId, filename = 'Forensic_Report.pdf') => {
      const token = localStorage.getItem(TOKEN_KEY);
      const response = await axios({
        url: `${API_BASE_URL}/api/reports/download/${reportId}`,
        method: 'GET',
        responseType: 'blob',
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      const blob = new Blob([response.data], { type: 'application/pdf' });
      const link = document.createElement('a');
      link.href = window.URL.createObjectURL(blob);
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
    },
    downloadPDF: async (investigationId, reportType = 'complete') => {
      const token = localStorage.getItem(TOKEN_KEY);
      const response = await axios({
        url: `${API_BASE_URL}/api/reports/${investigationId}/pdf?report_type=${reportType}`,
        method: 'GET',
        responseType: 'blob',
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      const blob = new Blob([response.data], { type: 'application/pdf' });
      const link = document.createElement('a');
      link.href = window.URL.createObjectURL(blob);
      link.download = `Forensic_Report_${investigationId}_${reportType}.pdf`;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
    },
  },

  // ── Audit Logs ────────────────────────────────────────────────────────────
  auditLogs: {
    getAll: (params) => client.get('/api/audit/', { params }),
    getById: (id) => client.get(`/api/audit/${id}`),
    getSummary: (params) => client.get('/api/audit/summary', { params }),
    verify: (params) => client.get('/api/audit/verify', { params }),
  },

  // ── Settings ──────────────────────────────────────────────────────────────
  settings: {
    getProfile: () => client.get('/api/settings/profile'),
    updateProfile: (data) => client.put('/api/settings/profile', data),
    getPreferences: () => client.get('/api/settings/preferences'),
    updatePreferences: (data) => client.put('/api/settings/preferences', data),
    changePassword: (data) => client.put('/api/settings/password', data),
    getSecurityInfo: () => client.get('/api/settings/security'),
    getSystemStatus: () => client.get('/api/settings/system-status'),
    admin: {
      getUsers: () => client.get('/api/settings/admin/users'),
      createUser: (data) => client.post('/api/settings/admin/users', data),
      updateUserStatus: (userId, status) =>
        client.put(`/api/settings/admin/users/${userId}/status`, { status }),
    },
  },

  // ── System Health ─────────────────────────────────────────────────────────
  health: {
    check: () => client.get('/api/health'),
  },
};

export default api;
