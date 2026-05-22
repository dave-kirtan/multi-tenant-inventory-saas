/**
 * Inventory Page
 *
 * Stock management:
 * - View all inventory with product details
 * - Adjust quantity (add/remove stock with reason)
 * - Edit reorder point inline
 * - Reserve stock (for orders)
 * - Release reserved stock
 * - Low stock highlighting
 * - Filter by low stock only
 */

import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import * as z from "zod";
import {
  AlertTriangle,
  Package,
  TrendingDown,
  TrendingUp,
  Warehouse,
  DollarSign,
  BarChart3,
  Pencil,
  Check,
  X,
  Plus,
} from "lucide-react";
import { productsApi } from "@/api/products";
import type { Product } from "@/lib/types";
import { inventoryApi } from "@/api/inventory";
import type { Inventory, InventoryAdjustment } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
  DialogClose,
} from "@/components/ui/dialog";
import { isApiError } from "@/lib/api-client";
import { formatCurrency } from "@/lib/utils";
import { useTheme } from "@/hooks/use-theme";
import { toast } from "sonner";

const adjustmentSchema = z.object({
  product_id: z.number(),
  quantity_change: z.coerce
    .number()
    .refine((val) => val !== 0, "Change cannot be zero"),
  reason: z.string().min(3, "Reason must be at least 3 characters"),
});

type AdjustmentForm = z.infer<typeof adjustmentSchema>;

export function InventoryPage() {
  const queryClient = useQueryClient();
  const { isDark } = useTheme();
  const [lowStockOnly, setLowStockOnly] = useState(false);
  const [adjustingItem, setAdjustingItem] = useState<Inventory | null>(null);
  const [editingReorderPoint, setEditingReorderPoint] = useState<number | null>(null);
  const [reorderPointValue, setReorderPointValue] = useState<string>("");
  const [editingReserved, setEditingReserved] = useState<number | null>(null);
  const [reserveEditValue, setReserveEditValue] = useState<string>("");
  const [addingInventory, setAddingInventory] = useState(false);
  const [newInv, setNewInv] = useState({ product_id: 0, quantity: 0, warehouse_location: 'Main Warehouse', reorder_point: 20 });
  const [addError, setAddError] = useState<string | null>(null);

  const { data: inventory = [], isLoading } = useQuery({
    queryKey: ["inventory", lowStockOnly],
    queryFn: () =>
      inventoryApi.getAll({
        low_stock_only: lowStockOnly,
        include_product: true,
      }),
  });

  const { data: valueData } = useQuery({
    queryKey: ["inventory-value"],
    queryFn: () => inventoryApi.getValue(),
  });

  const { data: lowStockItems = [] } = useQuery({
    queryKey: ["low-stock"],
    queryFn: () => inventoryApi.getLowStock(),
  });

  // Fetch products for the "Add Inventory" dropdown
  const { data: allProducts = [] } = useQuery<Product[]>({
    queryKey: ["products-for-inventory"],
    queryFn: () => productsApi.getAll({ limit: 500 }),
    enabled: addingInventory,
  });

  // Products that don't have an inventory record yet
  const productsWithoutInventory = allProducts.filter(
    (p) => !inventory.some((inv) => inv.product_id === p.id)
  );

  const createInventoryMutation = useMutation({
    mutationFn: () => inventoryApi.create(newInv),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["inventory"] });
      queryClient.invalidateQueries({ queryKey: ["inventory-value"] });
      queryClient.invalidateQueries({ queryKey: ["low-stock"] });
      setAddingInventory(false);
      setNewInv({ product_id: 0, quantity: 0, warehouse_location: 'Main Warehouse', reorder_point: 20 });
      setAddError(null);
      toast.success("Inventory record created");
    },
    onError: (error: any) => {
      setAddError(isApiError(error) ? error.response.data.detail : "Failed to create inventory");
    },
  });

  const adjustMutation = useMutation({
    mutationFn: (data: InventoryAdjustment) => inventoryApi.adjust(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["inventory"] });
      queryClient.invalidateQueries({ queryKey: ["inventory-value"] });
      queryClient.invalidateQueries({ queryKey: ["low-stock"] });
      setAdjustingItem(null);
      toast.success("Inventory adjusted successfully");
    },
    onError: (error: any) => {
      toast.error(
        isApiError(error) ? error.response.data.detail : "Failed to adjust inventory"
      );
    },
  });

  const updateReorderPointMutation = useMutation({
    mutationFn: ({ id, reorder_point }: { id: number; reorder_point: number }) =>
      inventoryApi.update(id, { reorder_point }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["inventory"] });
      queryClient.invalidateQueries({ queryKey: ["low-stock"] });
      setEditingReorderPoint(null);
      toast.success("Reorder point updated");
    },
    onError: (error: any) => {
      toast.error(
        isApiError(error) ? error.response.data.detail : "Failed to update reorder point"
      );
    },
  });

  const reserveMutation = useMutation({
    mutationFn: ({ product_id, quantity }: { product_id: number; quantity: number }) =>
      inventoryApi.reserve(product_id, quantity),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["inventory"] });
      queryClient.invalidateQueries({ queryKey: ["inventory-value"] });
      queryClient.invalidateQueries({ queryKey: ["low-stock"] });
      setEditingReserved(null);
      toast.success("Stock reserved successfully");
    },
    onError: (error: any) => {
      toast.error(
        isApiError(error) ? error.response.data.detail : "Failed to reserve stock"
      );
    },
  });

  const unreserveMutation = useMutation({
    mutationFn: ({ product_id, quantity }: { product_id: number; quantity: number }) =>
      inventoryApi.release(product_id, quantity),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["inventory"] });
      queryClient.invalidateQueries({ queryKey: ["inventory-value"] });
      queryClient.invalidateQueries({ queryKey: ["low-stock"] });
      setEditingReserved(null);
      toast.success("Stock unreserved successfully");
    },
    onError: (error: any) => {
      toast.error(
        isApiError(error) ? error.response.data.detail : "Failed to unreserve stock"
      );
    },
  });

  const handleStartEditReorderPoint = (item: Inventory) => {
    setEditingReorderPoint(item.id);
    setReorderPointValue(String(item.reorder_point));
  };

  const handleSaveReorderPoint = (id: number) => {
    const parsed = parseInt(reorderPointValue, 10);
    if (isNaN(parsed) || parsed < 0) {
      toast.error("Reorder point must be a non-negative number");
      return;
    }
    updateReorderPointMutation.mutate({ id, reorder_point: parsed });
  };

  const handleCancelEditReorderPoint = () => {
    setEditingReorderPoint(null);
    setReorderPointValue("");
  };

  const handleStartEditReserved = (item: Inventory) => {
    setEditingReserved(item.id);
    setReserveEditValue(String(item.reserved_quantity));
  };

  const handleSaveReserved = (item: Inventory) => {
    const parsed = parseInt(reserveEditValue, 10);
    if (isNaN(parsed) || parsed < 0) {
      toast.error("Reserved quantity must be a non-negative number");
      return;
    }

    const delta = parsed - item.reserved_quantity;
    if (delta === 0) {
      setEditingReserved(null);
      return;
    }

    if (delta > 0) {
      // Reserve more
      reserveMutation.mutate({ product_id: item.product_id, quantity: delta });
    } else {
      // Unreserve
      unreserveMutation.mutate({ product_id: item.product_id, quantity: Math.abs(delta) });
    }
  };

  const handleCancelEditReserved = () => {
    setEditingReserved(null);
    setReserveEditValue("");
  };

  // Computed stat cards
  const statCards = [
    {
      label: 'Total Value',
      value: valueData ? formatCurrency(valueData.total_value) : '—',
      sub: `${valueData?.total_items ?? 0} products · ${valueData?.total_quantity ?? 0} units`,
      icon: DollarSign,
      iconBg: isDark ? 'bg-emerald-500/15 text-emerald-300' : 'bg-emerald-100 text-emerald-600',
      glow: 'from-emerald-500 to-teal-500',
    },
    {
      label: 'Low Stock',
      value: String(lowStockItems.length),
      sub: 'Items below reorder point',
      icon: AlertTriangle,
      iconBg: isDark ? 'bg-amber-500/15 text-amber-300' : 'bg-amber-100 text-amber-600',
      glow: 'from-amber-500 to-orange-500',
    },
    {
      label: 'Total Items',
      value: String(inventory.length),
      sub: 'Inventory records tracked',
      icon: BarChart3,
      iconBg: isDark ? 'bg-indigo-500/15 text-indigo-300' : 'bg-indigo-100 text-indigo-600',
      glow: 'from-indigo-500 to-violet-500',
    },
  ];

  return (
    <div className="space-y-6 animate-fadeIn">
      {/* ── Page Header ──────────────────────── */}
      <div className="flex flex-col gap-1 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <div className={`flex h-7 w-7 items-center justify-center rounded-lg ${isDark ? 'bg-emerald-500/15' : 'bg-emerald-100'}`}>
              <Warehouse className={`h-4 w-4 ${isDark ? 'text-emerald-300' : 'text-emerald-600'}`} />
            </div>
            <h1 className={`text-2xl font-bold tracking-tight ${isDark ? 'text-white' : 'text-slate-900'}`}>Inventory</h1>
          </div>
          <p className={`text-sm ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>Track and manage stock levels</p>
        </div>

        {/* Action buttons */}
        <div className="flex items-center gap-2 mt-3 sm:mt-0">
          <button
            onClick={() => setLowStockOnly(!lowStockOnly)}
            className={`flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-medium transition-all duration-200 ${lowStockOnly
              ? 'bg-amber-500/20 text-amber-200 ring-1 ring-amber-500/30 shadow-lg shadow-amber-500/10'
              : isDark
                ? 'border border-white/10 bg-white/5 text-slate-400 hover:bg-white/8 hover:text-white'
                : 'border border-slate-200 bg-white text-slate-500 hover:bg-slate-50 hover:text-slate-700 shadow-sm'
              }`}
          >
            <AlertTriangle className="h-4 w-4" />
            {lowStockOnly ? 'Showing Low Stock' : 'All Stock'}
          </button>
          <Button onClick={() => { setAddingInventory(true); setAddError(null); }} className="gap-2">
            <Plus className="h-4 w-4" />
            Add Inventory
          </Button>
        </div>
      </div>

      {/* ── Summary Cards ────────────────────── */}
      <div className="grid gap-4 sm:grid-cols-3">
        {statCards.map((card) => (
          <div
            key={card.label}
            className={`group relative overflow-hidden rounded-2xl border p-5 backdrop-blur-sm transition-all duration-300 ${isDark
              ? 'border-white/8 bg-white/4 hover:bg-white/6'
              : 'border-slate-200 bg-white hover:bg-slate-50 shadow-sm'
              }`}
          >
            <div className={`pointer-events-none absolute -right-4 -top-4 h-20 w-20 rounded-full bg-gradient-to-br ${card.glow} opacity-10 blur-2xl`} />
            <div className="flex items-center justify-between">
              <div className={`flex h-9 w-9 items-center justify-center rounded-xl ${card.iconBg}`}>
                <card.icon className="h-4.5 w-4.5" style={{ width: '18px', height: '18px' }} />
              </div>
            </div>
            <div className="mt-3">
              <p className={`text-xl font-bold ${isDark ? 'text-white' : 'text-slate-900'}`}>{card.value}</p>
              <p className={`mt-0.5 text-[10px] font-semibold uppercase tracking-wider ${isDark ? 'text-slate-500' : 'text-slate-400'}`}>{card.label}</p>
              <p className={`text-xs mt-0.5 ${isDark ? 'text-slate-600' : 'text-slate-400'}`}>{card.sub}</p>
            </div>
          </div>
        ))}
      </div>

      {/* ── Table ────────────────────────────── */}
      <div className={`rounded-2xl border backdrop-blur-sm overflow-hidden shadow-xl ${isDark
        ? 'border-white/8 bg-white/4 shadow-black/20'
        : 'border-slate-200 bg-white shadow-slate-200/60'
        }`}>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className={`border-b ${isDark ? 'border-white/8 bg-white/3' : 'border-slate-100 bg-slate-50/80'}`}>
                {['Product', 'SKU', 'Qty', 'Reserved', 'Available', 'Reorder Pt', 'Location', 'Actions'].map((h) => (
                  <th
                    key={h}
                    className={`px-5 py-3.5 text-[10px] font-semibold uppercase tracking-widest ${isDark ? 'text-slate-500' : 'text-slate-400'} ${h === 'Actions' ? 'text-right' : h === 'Qty' || h === 'Reserved' || h === 'Available' || h === 'Reorder Pt' ? 'text-center' : 'text-left'}`}
                  >
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className={`divide-y ${isDark ? 'divide-white/5' : 'divide-slate-100'}`}>
              {isLoading ? (
                [...Array(4)].map((_, i) => (
                  <tr key={i}>
                    {[...Array(8)].map((_, j) => (
                      <td key={j} className="px-5 py-4">
                        <div className="skeleton h-4 rounded" style={{ width: `${50 + Math.random() * 50}%` }} />
                      </td>
                    ))}
                  </tr>
                ))
              ) : inventory.length === 0 ? (
                <tr>
                  <td colSpan={8} className="py-16 text-center">
                    <Warehouse className={`mx-auto mb-3 h-10 w-10 ${isDark ? 'text-slate-700' : 'text-slate-300'}`} />
                    <p className={`text-sm font-medium ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>
                      {lowStockOnly ? 'No low stock items' : 'No inventory records found'}
                    </p>
                  </td>
                </tr>
              ) : (
                inventory.map((item) => (
                  <tr
                    key={item.id}
                    className={`group transition-colors duration-150 ${isDark ? 'hover:bg-white/3' : 'hover:bg-slate-50'} ${item.needs_reorder ? (isDark ? 'bg-amber-500/3 border-l-2 border-l-amber-500/30' : 'bg-amber-50/50 border-l-2 border-l-amber-400/40') : ''
                      }`}
                  >
                    <td className="px-5 py-4">
                      <div className="flex items-center gap-2">
                        <span className={`font-medium ${isDark ? 'text-white' : 'text-slate-900'}`}>{item.product?.name}</span>
                        {item.needs_reorder && (
                          <Badge variant="warning">Low</Badge>
                        )}
                      </div>
                    </td>
                    <td className="px-5 py-4">
                      <code className={`rounded-lg px-2 py-0.5 text-xs font-mono ring-1 ${isDark
                        ? 'bg-indigo-500/10 text-indigo-300 ring-indigo-500/20'
                        : 'bg-indigo-50 text-indigo-600 ring-indigo-200/60'
                        }`}>
                        {item.product?.sku}
                      </code>
                    </td>
                    <td className={`px-5 py-4 text-center font-semibold ${isDark ? 'text-white' : 'text-slate-900'}`}>
                      {item.quantity}
                    </td>
                    <td className={`px-5 py-4 text-center ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>
                      {editingReserved === item.id ? (
                        <div className="flex items-center justify-center gap-1">
                          <input
                            type="number"
                            value={reserveEditValue}
                            onChange={(e) => setReserveEditValue(e.target.value)}
                            onKeyDown={(e) => {
                              if (e.key === 'Enter') handleSaveReserved(item);
                              if (e.key === 'Escape') handleCancelEditReserved();
                            }}
                            className={`w-16 rounded-lg border px-2 py-1 text-center text-xs font-medium outline-none transition-colors ${isDark
                              ? 'border-indigo-500/30 bg-slate-800 text-white focus:border-indigo-400'
                              : 'border-indigo-300 bg-white text-slate-900 focus:border-indigo-500'
                              }`}
                            autoFocus
                            min={0}
                            max={item.quantity}
                          />
                          <button
                            onClick={() => handleSaveReserved(item)}
                            className="rounded-md p-1 text-emerald-400 hover:bg-emerald-500/15 transition-colors"
                            title="Save"
                          >
                            <Check className="h-3.5 w-3.5" />
                          </button>
                          <button
                            onClick={handleCancelEditReserved}
                            className={`rounded-md p-1 transition-colors ${isDark ? 'text-slate-400 hover:bg-white/10' : 'text-slate-400 hover:bg-slate-100'}`}
                            title="Cancel"
                          >
                            <X className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      ) : (
                        <button
                          onClick={() => handleStartEditReserved(item)}
                          className={`group/rs inline-flex items-center gap-1.5 rounded-lg px-2 py-1 text-xs font-medium transition-all duration-200 ${isDark
                            ? 'text-slate-400 hover:bg-white/8 hover:text-white'
                            : 'text-slate-500 hover:bg-slate-100 hover:text-slate-800'
                            }`}
                          title="Click to edit reserved quantity"
                        >
                          {item.reserved_quantity}
                          <Pencil className="h-3 w-3 opacity-0 group-hover/rs:opacity-60 transition-opacity" />
                        </button>
                      )}
                    </td>
                    <td className="px-5 py-4 text-center">
                      <span
                        className={
                          item.available_quantity <= item.reorder_point
                            ? 'font-semibold text-amber-500'
                            : isDark ? 'text-slate-300' : 'text-slate-600'
                        }
                      >
                        {item.available_quantity}
                      </span>
                    </td>
                    <td className="px-5 py-4 text-center">
                      {editingReorderPoint === item.id ? (
                        <div className="flex items-center justify-center gap-1">
                          <input
                            type="number"
                            value={reorderPointValue}
                            onChange={(e) => setReorderPointValue(e.target.value)}
                            onKeyDown={(e) => {
                              if (e.key === 'Enter') handleSaveReorderPoint(item.id);
                              if (e.key === 'Escape') handleCancelEditReorderPoint();
                            }}
                            className={`w-16 rounded-lg border px-2 py-1 text-center text-xs font-medium outline-none transition-colors ${isDark
                              ? 'border-indigo-500/30 bg-slate-800 text-white focus:border-indigo-400'
                              : 'border-indigo-300 bg-white text-slate-900 focus:border-indigo-500'
                              }`}
                            autoFocus
                            min={0}
                          />
                          <button
                            onClick={() => handleSaveReorderPoint(item.id)}
                            className="rounded-md p-1 text-emerald-400 hover:bg-emerald-500/15 transition-colors"
                            title="Save"
                          >
                            <Check className="h-3.5 w-3.5" />
                          </button>
                          <button
                            onClick={handleCancelEditReorderPoint}
                            className={`rounded-md p-1 transition-colors ${isDark ? 'text-slate-400 hover:bg-white/10' : 'text-slate-400 hover:bg-slate-100'}`}
                            title="Cancel"
                          >
                            <X className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      ) : (
                        <button
                          onClick={() => handleStartEditReorderPoint(item)}
                          className={`group/rp inline-flex items-center gap-1.5 rounded-lg px-2 py-1 text-xs font-medium transition-all duration-200 ${isDark
                            ? 'text-slate-400 hover:bg-white/8 hover:text-white'
                            : 'text-slate-500 hover:bg-slate-100 hover:text-slate-800'
                            }`}
                          title="Click to edit reorder point"
                        >
                          {item.reorder_point}
                          <Pencil className="h-3 w-3 opacity-0 group-hover/rp:opacity-60 transition-opacity" />
                        </button>
                      )}
                    </td>
                    <td className={`px-5 py-4 text-sm ${isDark ? 'text-slate-500' : 'text-slate-500'}`}>
                      {item.warehouse_location}
                    </td>
                    <td className="px-5 py-4">
                      <div className="flex items-center justify-end">
                        <button
                          onClick={() => setAdjustingItem(item)}
                          className={`inline-flex items-center justify-center rounded-xl px-3 py-1 text-xs font-medium transition-all duration-200 ${isDark
                            ? 'bg-indigo-500/10 text-indigo-300 hover:bg-indigo-500/20 hover:text-indigo-200'
                            : 'bg-indigo-50 text-indigo-600 hover:bg-indigo-100 hover:text-indigo-700 ring-1 ring-indigo-200/50'
                            }`}
                        >
                          Adjust
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
        {inventory.length > 0 && (
          <div className={`border-t px-5 py-3 text-xs ${isDark ? 'border-white/8 text-slate-600' : 'border-slate-100 text-slate-400'}`}>
            {inventory.length} record{inventory.length !== 1 ? 's' : ''} total
          </div>
        )}
      </div>

      {/* Adjust Dialog */}
      {adjustingItem && (
        <AdjustmentDialog
          item={adjustingItem}
          open={!!adjustingItem}
          onClose={() => setAdjustingItem(null)}
          onSubmit={(data) => adjustMutation.mutate(data)}
          isSubmitting={adjustMutation.isPending}
        />
      )}

      {/* ── Add Inventory Dialog ──────────────── */}
      <Dialog open={addingInventory} onOpenChange={() => { setAddingInventory(false); setAddError(null); }}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Add Inventory</DialogTitle>
          </DialogHeader>
          <p className={`text-sm mb-4 ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>
            Create a new inventory record for a product that doesn't have one yet.
          </p>

          {addError && (
            <div className="flex items-start gap-3 rounded-xl bg-rose-500/10 border border-rose-500/20 p-3.5 mb-3">
              <p className="text-sm text-rose-300">{addError}</p>
            </div>
          )}

          <div className="space-y-4">
            {/* Product select */}
            <div>
              <Label>Product *</Label>
              <select
                value={newInv.product_id}
                onChange={(e) => setNewInv({ ...newInv, product_id: parseInt(e.target.value, 10) })}
                className={`mt-1.5 w-full rounded-xl border px-3 py-2.5 text-sm transition-colors focus:outline-none focus:ring-2 focus:ring-indigo-500/40 ${isDark
                    ? 'border-white/10 bg-white/5 text-white'
                    : 'border-slate-200 bg-white text-slate-900'
                  }`}
              >
                <option value={0} disabled>Select a product…</option>
                {productsWithoutInventory.map((p) => (
                  <option key={p.id} value={p.id} className={isDark ? 'bg-slate-800 text-white' : ''}>
                    {p.name} ({p.sku})
                  </option>
                ))}
              </select>
              {productsWithoutInventory.length === 0 && allProducts.length > 0 && (
                <p className={`mt-1.5 text-xs ${isDark ? 'text-amber-400' : 'text-amber-600'}`}>
                  All products already have inventory records.
                </p>
              )}
            </div>

            {/* Initial quantity */}
            <div>
              <Label>Initial Quantity *</Label>
              <Input
                type="number"
                min={0}
                value={newInv.quantity}
                onChange={(e) => setNewInv({ ...newInv, quantity: parseInt(e.target.value, 10) || 0 })}
              />
            </div>

            {/* Warehouse location */}
            <div>
              <Label>Warehouse Location</Label>
              <Input
                value={newInv.warehouse_location}
                onChange={(e) => setNewInv({ ...newInv, warehouse_location: e.target.value })}
                placeholder="Main Warehouse"
              />
            </div>

            {/* Reorder point */}
            <div>
              <Label>Reorder Point</Label>
              <Input
                type="number"
                min={0}
                value={newInv.reorder_point}
                onChange={(e) => setNewInv({ ...newInv, reorder_point: parseInt(e.target.value, 10) || 0 })}
              />
              <p className={`mt-1 text-[11px] ${isDark ? 'text-slate-600' : 'text-slate-400'}`}>
                You'll get low-stock alerts when quantity drops below this number.
              </p>
            </div>
          </div>

          <DialogFooter>
            <Button variant="outline" onClick={() => { setAddingInventory(false); setAddError(null); }}>
              Cancel
            </Button>
            <Button
              onClick={() => createInventoryMutation.mutate()}
              disabled={!newInv.product_id || createInventoryMutation.isPending}
            >
              {createInventoryMutation.isPending ? 'Creating…' : 'Create Inventory'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}

// ── Adjustment Dialog ─────────────────────────────────────────────────────────

interface AdjustmentDialogProps {
  item: Inventory;
  open: boolean;
  onClose: () => void;
  onSubmit: (data: InventoryAdjustment) => void;
  isSubmitting: boolean;
}

function AdjustmentDialog({
  item,
  open,
  onClose,
  onSubmit,
  isSubmitting,
}: AdjustmentDialogProps) {
  const [isAdding, setIsAdding] = useState(true);

  const {
    register,
    handleSubmit,
    reset,
    watch,
    setValue,
    formState: { errors },
  } = useForm<AdjustmentForm>({
    resolver: zodResolver(adjustmentSchema),
    defaultValues: {
      product_id: item.product_id,
      quantity_change: 0,
      reason: "",
    },
  });

  const quantityChange = watch("quantity_change");
  const newQuantity = item.quantity + (Number(quantityChange) || 0);

  const handleClose = () => {
    reset();
    onClose();
  };

  const handleToggle = (adding: boolean) => {
    setIsAdding(adding);
    const current = Math.abs(Number(quantityChange) || 0);
    setValue("quantity_change", adding ? current : -current);
  };

  return (
    <Dialog open={open} onOpenChange={handleClose}>
      <DialogContent>
        <DialogClose onClick={handleClose} />
        <DialogHeader>
          <DialogTitle>Adjust Inventory</DialogTitle>
        </DialogHeader>

        {/* Product info */}
        <div className="rounded-xl border border-white/8 bg-white/4 p-4 flex items-center gap-4">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-indigo-500/15">
            <Package className="h-5 w-5 text-indigo-300" />
          </div>
          <div>
            <p className="text-xs text-slate-500 font-medium uppercase tracking-wider">Product</p>
            <p className="text-sm font-semibold text-white">{item.product?.name}</p>
          </div>
          <div className="ml-auto text-right">
            <p className="text-xs text-slate-500 font-medium uppercase tracking-wider">Current Stock</p>
            <p className="text-2xl font-bold text-white">{item.quantity}</p>
          </div>
        </div>

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          {/* Action toggle */}
          <div>
            <Label>Action</Label>
            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                onClick={() => handleToggle(true)}
                className={`flex items-center gap-2.5 rounded-xl border px-4 py-3 text-sm font-medium transition-all duration-200 ${isAdding
                  ? 'border-emerald-500/40 bg-emerald-500/15 text-emerald-200 shadow-sm shadow-emerald-500/10'
                  : 'border-white/10 bg-white/3 text-slate-400 hover:bg-white/6'
                  }`}
              >
                <TrendingUp className="h-4 w-4" />
                Add Stock
              </button>
              <button
                type="button"
                onClick={() => handleToggle(false)}
                className={`flex items-center gap-2.5 rounded-xl border px-4 py-3 text-sm font-medium transition-all duration-200 ${!isAdding
                  ? 'border-rose-500/40 bg-rose-500/15 text-rose-200 shadow-sm shadow-rose-500/10'
                  : 'border-white/10 bg-white/3 text-slate-400 hover:bg-white/6'
                  }`}
              >
                <TrendingDown className="h-4 w-4" />
                Remove Stock
              </button>
            </div>
          </div>

          <div>
            <Label htmlFor="quantity">Quantity *</Label>
            <Input
              id="quantity"
              type="number"
              {...register("quantity_change")}
              disabled={isSubmitting}
              placeholder="Enter amount"
              onChange={(e) => {
                const val = parseFloat(e.target.value);
                setValue("quantity_change", isAdding ? Math.abs(val) : -Math.abs(val));
              }}
            />
            {errors.quantity_change && (
              <p className="mt-1 text-xs text-rose-400">{errors.quantity_change.message}</p>
            )}
            {newQuantity !== item.quantity && (
              <div className="mt-2 flex items-center gap-2 rounded-lg bg-white/4 border border-white/8 px-3 py-2">
                <span className="text-xs text-slate-500">New quantity:</span>
                <span className="text-sm font-bold text-white">{newQuantity}</span>
                {newQuantity < item.quantity ? (
                  <TrendingDown className="h-3.5 w-3.5 text-rose-400 ml-auto" />
                ) : (
                  <TrendingUp className="h-3.5 w-3.5 text-emerald-400 ml-auto" />
                )}
              </div>
            )}
          </div>

          <div>
            <Label htmlFor="reason">Reason *</Label>
            <Input
              id="reason"
              placeholder="e.g., Shipment received from supplier"
              {...register("reason")}
              disabled={isSubmitting}
            />
            {errors.reason && (
              <p className="mt-1 text-xs text-rose-400">{errors.reason.message}</p>
            )}
          </div>

          <DialogFooter>
            <Button type="button" variant="outline" onClick={handleClose} disabled={isSubmitting}>
              Cancel
            </Button>
            <Button type="submit" disabled={isSubmitting}>
              {isSubmitting ? "Adjusting…" : "Adjust Inventory"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
