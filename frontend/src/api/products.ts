/**
 * Products API
 *
 * All product-related API calls.
 * CRUD operations for managing products.
 */

import { apiClient } from "@/lib/api-client";
import type { Product } from "@/lib/types";

export interface CreateProductRequest {
  sku: string;
  name: string;
  description?: string;
  category?: string;
  unit_price: number;
  currency?: string;
  weight?: number;
  dimensions?: string;
  supplier_id: number;
}

export interface UpdateProductRequest extends Partial<CreateProductRequest> { }

export const productsApi = {
  /**
   * Get all products with optional filters
   */
  async getAll(params?: {
    search?: string;
    category?: string;
    supplier_id?: number;
    include_supplier?: boolean;
    skip?: number;
    limit?: number;
  }): Promise<Product[]> {
    const { data } = await apiClient.get<Product[]>("/products", { params });
    return data;
  },

  /**
   * Get a single product by ID
   */
  async getById(id: number, include_supplier = true): Promise<Product> {
    const { data } = await apiClient.get<Product>(`/products/${id}`, {
      params: { include_supplier },
    });
    return data;
  },

  /**
   * Create a new product
   */
  async create(product: CreateProductRequest): Promise<Product> {
    const { data } = await apiClient.post<Product>("/products", product);
    return data;
  },

  /**
   * Update an existing product
   */
  async update(id: number, updates: UpdateProductRequest): Promise<Product> {
    const { data } = await apiClient.patch<Product>(`/products/${id}`, updates);
    return data;
  },

  /**
   * Update product price only
   */
  async updatePrice(id: number, new_price: number): Promise<Product> {
    const { data } = await apiClient.patch<Product>(
      `/products/${id}/price?new_price=${new_price}`,
    );
    return data;
  },

  /**
   * Delete a product
   */
  async delete(id: number): Promise<void> {
    await apiClient.delete(`/products/${id}`);
  },
};
