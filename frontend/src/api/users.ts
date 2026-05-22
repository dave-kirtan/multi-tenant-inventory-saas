/**
 * Users API
 *
 * User management endpoints for admins.
 * Maps to backend /api/users routes.
 */

import { apiClient } from '@/lib/api-client';
import type { User, UserRole } from '@/lib/types';

export interface UserListResponse {
    users: User[];
    total: number;
    skip: number;
    limit: number;
}

export interface UpdateUserRequest {
    full_name?: string;
    role?: UserRole;
    is_active?: boolean;
}

export const usersApi = {
    /**
     * List all users in current tenant
     * Backend: GET /users
     */
    async getAll(params?: {
        skip?: number;
        limit?: number;
        active_only?: boolean;
    }): Promise<UserListResponse> {
        const { data } = await apiClient.get<UserListResponse>('/users', { params });
        return data;
    },

    /**
     * Get a single user by ID
     * Backend: GET /users/:id
     */
    async getById(id: number): Promise<User> {
        const { data } = await apiClient.get<User>(`/users/${id}`);
        return data;
    },

    /**
     * Update a user's profile or role
     * Backend: PATCH /users/:id
     */
    async update(id: number, updates: UpdateUserRequest): Promise<User> {
        const { data } = await apiClient.patch<User>(`/users/${id}`, updates);
        return data;
    },

    /**
     * Change a user's role
     * Backend: POST /users/:id/change-role?new_role=...
     */
    async changeRole(id: number, newRole: UserRole): Promise<User> {
        const { data } = await apiClient.post<User>(
            `/users/${id}/change-role`,
            null,
            { params: { new_role: newRole } }
        );
        return data;
    },

    /**
     * Deactivate a user (soft delete)
     * Backend: POST /users/:id/deactivate
     */
    async deactivate(id: number): Promise<User> {
        const { data } = await apiClient.post<User>(`/users/${id}/deactivate`);
        return data;
    },

    /**
     * Reactivate a user
     * Backend: POST /users/:id/activate
     */
    async activate(id: number): Promise<User> {
        const { data } = await apiClient.post<User>(`/users/${id}/activate`);
        return data;
    },

    /**
     * Delete a user permanently
     * Backend: DELETE /users/:id
     */
    async delete(id: number): Promise<void> {
        await apiClient.delete(`/users/${id}`);
    },

    /**
     * List ALL users across all tenants (Super Admin only)
     * Backend: GET /users/admin/all
     */
    async getAllCrossTenant(params?: {
        skip?: number;
        limit?: number;
    }): Promise<UserListResponse> {
        const { data } = await apiClient.get<UserListResponse>('/users/admin/all', { params });
        return data;
    },

    /**
     * Create a new team member via /auth/register
     * Requires admin role — backend validates tenant_id
     */
    async createUser(userData: {
        email: string;
        password: string;
        full_name?: string;
        role: UserRole;
        tenant_id: number;
    }): Promise<User> {
        const { data } = await apiClient.post<User>('/auth/register', userData);
        return data;
    },
};
