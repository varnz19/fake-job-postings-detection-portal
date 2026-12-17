const RAW_BASE_URL = import.meta.env.VITE_API_BASE_URL || '';
const API_BASE = RAW_BASE_URL.endsWith('/') ? RAW_BASE_URL.slice(0, -1) : RAW_BASE_URL;

export class ApiError extends Error {
  constructor(message, status, fields = []) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.fields = fields;
  }
}

async function request(path, options = {}) {
  const url = `${API_BASE}${path}`;
  const headers = {
    Accept: 'application/json',
    ...(options.body ? { 'Content-Type': 'application/json' } : {}),
    ...(options.headers || {}),
  };

  let response;
  try {
    response = await fetch(url, {
      ...options,
      headers,
    });
  } catch (_networkErr) {
    throw new ApiError(
      'Unable to connect to the JobShield backend API. Please verify the server is running.',
      0
    );
  }

  let data = null;
  const contentType = response.headers.get('content-type') || '';
  if (contentType.includes('application/json')) {
    data = await response.json();
  }

  if (!response.ok) {
    const detail =
      (data && (data.detail || data.error)) ||
      `Request failed with HTTP status ${response.status}.`;
    const fields = (data && Array.isArray(data.fields) && data.fields) || [];
    throw new ApiError(typeof detail === 'string' ? detail : 'Validation failed.', response.status, fields);
  }

  return data;
}

export function analyzeJobPosting(payload) {
  return request('/api/analyze', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function fetchHistory({ limit = 50, offset = 0, riskCategory = '', search = '' } = {}) {
  const params = new URLSearchParams();
  params.set('limit', String(limit));
  params.set('offset', String(offset));
  if (riskCategory && riskCategory !== 'All') {
    params.set('risk_category', riskCategory);
  }
  if (search && search.trim()) {
    params.set('search', search.trim());
  }
  return request(`/api/history?${params.toString()}`);
}

export function fetchAnalysisById(id) {
  return request(`/api/history/${encodeURIComponent(id)}`);
}

export function deleteAnalysisById(id) {
  return request(`/api/history/${encodeURIComponent(id)}`, {
    method: 'DELETE',
  });
}

export function fetchDashboardStats() {
  return request('/api/stats');
}

export function fetchHealth() {
  return request('/api/health');
}
