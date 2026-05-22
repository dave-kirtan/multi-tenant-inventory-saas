/**
 * Tasks & Reports API
 * 
 * Background task management and report generation.
 */

import { apiClient } from '@/lib/api-client';
import type { TaskStatus } from '@/lib/types';

export interface TaskAccepted {
  job_id: string;
  status: string;
  message: string;
  poll_url: string;
}

export interface BulkImportRequest {
  products: Array<{
    sku: string;
    name: string;
    unit_price: number;
    supplier_id: number;
    description?: string;
    category?: string;
    currency?: string;
    weight?: number;
    dimensions?: string;
  }>;
}

export const tasksApi = {
  /**
   * Get task status by job ID
   */
  async getStatus(job_id: string): Promise<TaskStatus> {
    const { data } = await apiClient.get<TaskStatus>(`/tasks/${job_id}/status`);
    return data;
  },

  /**
   * Trigger manual low-stock check for current tenant
   */
  async triggerLowStockCheck(): Promise<TaskAccepted> {
    const { data } = await apiClient.post<TaskAccepted>(
      '/tasks/inventory/check-low-stock'
    );
    return data;
  },

  /**
   * Generate inventory report (background task)
   */
  async generateInventoryReport(): Promise<TaskAccepted> {
    const { data } = await apiClient.post<TaskAccepted>('/tasks/reports/inventory');
    return data;
  },

  /**
   * Bulk import products
   */
  async bulkImportProducts(request: BulkImportRequest): Promise<TaskAccepted> {
    const { data } = await apiClient.post<TaskAccepted>(
      '/tasks/products/bulk-import',
      request
    );
    return data;
  },

  /**
   * Poll task status until completion
   * Returns the final result when status is SUCCESS
   */
  async pollUntilComplete<T = any>(
    job_id: string,
    onProgress?: (status: TaskStatus) => void,
    intervalMs = 2000,
    timeoutMs = 300000 // 5 minutes
  ): Promise<T> {
    const startTime = Date.now();

    return new Promise((resolve, reject) => {
      const poll = async () => {
        try {
          const status = await this.getStatus(job_id);

          if (onProgress) {
            onProgress(status);
          }

          if (status.status === 'SUCCESS') {
            resolve(status.result as T);
            return;
          }

          if (status.status === 'FAILURE') {
            reject(new Error(status.error || 'Task failed'));
            return;
          }

          // Check timeout
          if (Date.now() - startTime > timeoutMs) {
            reject(new Error('Task polling timeout'));
            return;
          }

          // Continue polling
          setTimeout(poll, intervalMs);
        } catch (error) {
          reject(error);
        }
      };

      poll();
    });
  },
};
