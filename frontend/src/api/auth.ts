/**
 * Authentication API
 * 
 * All auth-related API calls go through these functions.
 * They handle token storage and user persistence.
 */

import { apiClient } from '@/lib/api-client';
import type { LoginRequest, LoginResponse, User } from '@/lib/types';

export const authApi = {
  /**
   * Login with email and password
   * On success, stores token and user in localStorage
   */
  async login(credentials: LoginRequest): Promise<LoginResponse> {
    const { data } = await apiClient.post<LoginResponse>('/auth/login', credentials);

    // Store token and user for persistence across page reloads
    localStorage.setItem('auth_token', data.access_token);
    localStorage.setItem('user', JSON.stringify(data.user));

    return data;
  },

  /**
   * Sign up: create a new tenant + admin account in one step.
   * On success, stores token and user (auto-login).
   */
  async signup(data: {
    company_name: string;
    admin_email: string;
    admin_password: string;
    admin_full_name?: string;
  }): Promise<LoginResponse> {
    const { data: resp } = await apiClient.post<LoginResponse>('/auth/signup', data);

    localStorage.setItem('auth_token', resp.access_token);
    localStorage.setItem('user', JSON.stringify(resp.user));

    return resp;
  },

  /**
   * Logout - clear local storage and call backend
   */
  async logout(): Promise<void> {
    try {
      await apiClient.post('/auth/logout');
    } finally {
      // Always clear local state even if the API call fails
      localStorage.removeItem('auth_token');
      localStorage.removeItem('user');
    }
  },

  /**
   * Get current user from API (refresh from server)
   */
  async getCurrentUser(): Promise<User> {
    const { data } = await apiClient.get<User>('/auth/me');
    localStorage.setItem('user', JSON.stringify(data));
    return data;
  },

  /**
   * Get stored user from localStorage (no API call)
   */
  getStoredUser(): User | null {
    const userJson = localStorage.getItem('user');
    if (!userJson) return null;

    try {
      return JSON.parse(userJson);
    } catch {
      return null;
    }
  },

  /**
   * Check if user is authenticated (has valid token)
   */
  isAuthenticated(): boolean {
    return !!localStorage.getItem('auth_token');
  },

  /**
   * Get stored token
   */
  getToken(): string | null {
    return localStorage.getItem('auth_token');
  },
};
