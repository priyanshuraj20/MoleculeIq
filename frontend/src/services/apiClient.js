/**
 * Shared HTTP Client Module using Axios.
 *
 * Provides Bearer token injection, automatic 401 JWT access-token refresh,
 * and clean cold-start / network error normalization.
 */

import axios from 'axios';
import { API_CONFIG } from '../config/api.config';

export const apiClient = axios.create({
  baseURL: API_CONFIG.baseURL,
  timeout: API_CONFIG.timeout,
  headers: API_CONFIG.headers,
  withCredentials: true,
});

let refreshPromise = null;

async function tryRefreshAccessToken() {
  if (!refreshPromise) {
    const refreshToken = localStorage.getItem('refresh_token');
    refreshPromise = axios
      .post(
        `${API_CONFIG.baseURL}/api/auth/refresh`,
        { refresh_token: refreshToken || null },
        { withCredentials: true }
      )
      .then((res) => {
        const { access_token, refresh_token } = res.data || {};
        if (access_token) {
          localStorage.setItem('access_token', access_token);
        }
        if (refresh_token) {
          localStorage.setItem('refresh_token', refresh_token);
        }
        return access_token || null;
      })
      .catch(() => {
        localStorage.removeItem('access_token');
        localStorage.removeItem('refresh_token');
        return null;
      })
      .finally(() => {
        refreshPromise = null;
      });
  }
  return refreshPromise;
}

apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

apiClient.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;
    const status = error.response?.status;

    const isAuthEndpoint = originalRequest?.url?.includes('/api/auth/');
    if (status === 401 && originalRequest && !originalRequest._retry && !isAuthEndpoint) {
      originalRequest._retry = true;
      const newToken = await tryRefreshAccessToken();
      if (newToken) {
        originalRequest.headers.Authorization = `Bearer ${newToken}`;
        return apiClient(originalRequest);
      }
    }

    if (!error.response || status === 502 || status === 503 || status === 504) {
      error.friendlyMessage = 'Backend server is starting up. Please wait a moment and try again.';
    } else {
      error.friendlyMessage =
        error.response?.data?.detail || error.message || 'An unexpected error occurred.';
    }
    return Promise.reject(error);
  }
);
