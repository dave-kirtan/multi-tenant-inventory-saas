/**
 * Inventory API
 * 
 * All inventory-related API calls.
 * Stock management, adjustments, and reporting.
 */

import { apiClient } from '@/lib/api-client';
import type { Inventory, InventoryAdjustment } from '@/lib/types';

export interface InventoryValueResponse {
  total_value: number;
  total_items: number;
  total_quantity: number;
  low_stock_count: number;
}

export const inventoryApi = {
  /**
   * Create a new inventory record for a product
   * Backend: POST /inventory
   */
  async create(data: {
    product_id: number;
    quantity: number;
    warehouse_location?: string;
    min_stock_level?: number;
    reorder_point?: number;
  }): Promise<Inventory> {
    const { data: result } = await apiClient.post<Inventory>('/inventory', data);
    return result;
  },

  /**
   * Get all inventory records with optional filters
   */
  async getAll(params?: {
    low_stock_only?: boolean;
    product_id?: number;
    include_product?: boolean;
    skip?: number;
    limit?: number;
  }): Promise<Inventory[]> {
    const { data } = await apiClient.get<Inventory[]>('/inventory', { params });
    return data;
  },

  /**
   * Get inventory for a specific product
   */
  async getByProductId(product_id: number): Promise<Inventory> {
    const { data } = await apiClient.get<Inventory>(`/inventory/product/${product_id}`);
    return data;
  },

  /**
   * Get inventory by ID
   */
  async getById(id: number, include_product = true): Promise<Inventory> {
    const { data } = await apiClient.get<Inventory>(`/inventory/${id}`, {
      params: { include_product },
    });
    return data;
  },

  /**
   * Adjust inventory quantity (add or remove stock)
   */
  async adjust(adjustment: InventoryAdjustment): Promise<Inventory> {
    const { data } = await apiClient.post<Inventory>('/inventory/adjust', adjustment);
    return data;
  },

  /**
   * Reserve stock for an order
   */
  async reserve(product_id: number, quantity: number): Promise<Inventory> {
    const { data } = await apiClient.post<Inventory>('/inventory/reserve', null, {
      params: { product_id, quantity },
    });
    return data;
  },

  /**
   * Release reserved stock
   * Backend endpoint: POST /inventory/unreserve
   */
  async release(product_id: number, quantity: number): Promise<Inventory> {
    const { data } = await apiClient.post<Inventory>('/inventory/unreserve', null, {
      params: { product_id, quantity },
    });
    return data;
  },

  /**
   * Get total inventory value / summary stats
   * Backend endpoint: GET /inventory/summary
   */
  async getValue(): Promise<InventoryValueResponse> {
    const { data } = await apiClient.get<InventoryValueResponse>('/inventory/summary');
    return data;
  },

  /**
   * Update inventory settings (reorder point, warehouse, etc.)
   * Backend endpoint: PATCH /inventory/:id
   */
  async update(id: number, data: Partial<Pick<Inventory, 'reorder_point' | 'min_stock_level' | 'warehouse_location'>>): Promise<Inventory> {
    const { data: result } = await apiClient.patch<Inventory>(`/inventory/${id}`, data);
    return result;
  },

  /**
   * Get low stock items (below reorder point)
   * Backend returns a plain Inventory[] array
   */
  async getLowStock(): Promise<Inventory[]> {
    const { data } = await apiClient.get<Inventory[]>('/inventory/low-stock');
    return data;
  },
};
