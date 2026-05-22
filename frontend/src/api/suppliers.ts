/**
 * Suppliers API
 * 
 * All supplier-related API calls.
 * CRUD operations for managing suppliers.
 */

import { apiClient } from '@/lib/api-client';
import type { Supplier } from '@/lib/types';

export interface CreateSupplierRequest {
  name: string;
  contact_person?: string;
  email?: string;
  phone?: string;
  address?: string;
  tax_id?: string;
  payment_terms?: string;
}

export interface UpdateSupplierRequest extends Partial<CreateSupplierRequest> {}

export const suppliersApi = {
  /**
   * Get all suppliers with optional filters
   */
  async getAll(params?: {
    search?: string;
    active_only?: boolean;
    skip?: number;
    limit?: number;
  }): Promise<Supplier[]> {
    const { data } = await apiClient.get<Supplier[]>('/suppliers', { params });
    return data;
  },

  /**
   * Get a single supplier by ID
   */
  async getById(id: number): Promise<Supplier> {
    const { data } = await apiClient.get<Supplier>(`/suppliers/${id}`);
    return data;
  },

  /**
   * Create a new supplier
   */
  async create(supplier: CreateSupplierRequest): Promise<Supplier> {
    const { data } = await apiClient.post<Supplier>('/suppliers', supplier);
    return data;
  },

  /**
   * Update an existing supplier
   */
  async update(id: number, updates: UpdateSupplierRequest): Promise<Supplier> {
    const { data } = await apiClient.patch<Supplier>(`/suppliers/${id}`, updates);
    return data;
  },

  /**
   * Delete a supplier
   */
  async delete(id: number): Promise<void> {
    await apiClient.delete(`/suppliers/${id}`);
  },

  /**
   * Deactivate a supplier (soft delete)
   */
  async deactivate(id: number): Promise<Supplier> {
    const { data } = await apiClient.post<Supplier>(`/suppliers/${id}/deactivate`);
    return data;
  },

  /**
   * Reactivate a supplier
   */
  async activate(id: number): Promise<Supplier> {
    const { data } = await apiClient.post<Supplier>(`/suppliers/${id}/activate`);
    return data;
  },
};
