import axios from 'axios';

const API_BASE_URL = 'http://localhost:8000/api/v1';

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Automatically attach Bearer token from localStorage for all FastAPI requests
api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('mrip_token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// JWTs expire after 60 minutes. Without this, an expired token makes every
// authenticated call fail silently (empty dropdowns, "no data" states) while
// the UI still looks logged in. Detect it once and force a clean re-login
// instead of leaving the app in a confusing half-broken state.
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401 && localStorage.getItem('mrip_token')) {
      localStorage.removeItem('mrip_user');
      localStorage.removeItem('mrip_token');
      window.dispatchEvent(new CustomEvent('mrip-session-expired'));
    }
    return Promise.reject(error);
  }
);

export default api;
