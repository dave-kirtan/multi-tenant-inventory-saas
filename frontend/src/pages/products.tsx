/**
 * Products Page
 *
 * Full CRUD for products:
 * - List products with supplier info
 * - Add new product (modal with supplier dropdown)
 * - Edit existing product
 * - Quick price edit (inline)
 * - Delete product
 * - Search and category filter
 */

import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import * as z from "zod";
import {
  Plus,
  Pencil,
  Trash2,
  Search,
  DollarSign,
  Package,
  Tag,
  ChevronDown,
  X,
} from "lucide-react";
import {
  productsApi,
  CreateProductRequest,
  UpdateProductRequest,
} from "@/api/products";
import { suppliersApi } from "@/api/suppliers";
import type { Product } from "@/lib/types";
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

const productSchema = z.object({
  sku: z.string().min(1, "SKU is required").max(50),
  name: z.string().min(1, "Name is required"),
  description: z.string().optional(),
  category: z.string().optional(),
  unit_price: z.coerce.number().positive("Price must be positive"),
  currency: z.string().default("USD"),
  weight: z.preprocess(
    (val) => {
      if (val === "" || val === null || val === undefined) return undefined;
      const n = Number(val);
      return isNaN(n) ? undefined : n;
    },
    z.number().positive("Weight must be positive").optional()
  ),
  dimensions: z.string().optional(),
  supplier_id: z.coerce.number().positive("Supplier is required"),
});

type ProductForm = z.infer<typeof productSchema>;

export function ProductsPage() {
  const queryClient = useQueryClient();
  const { isDark } = useTheme();
  const [search, setSearch] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [isAddOpen, setIsAddOpen] = useState(false);
  const [editingProduct, setEditingProduct] = useState<Product | null>(null);
  const [deletingProduct, setDeletingProduct] = useState<Product | null>(null);
  const [editingPrice, setEditingPrice] = useState<{
    id: number;
    price: number;
  } | null>(null);

  const { data: products = [], isLoading } = useQuery({
    queryKey: ["products", search, categoryFilter],
    queryFn: () =>
      productsApi.getAll({
        search: search || undefined,
        category: categoryFilter || undefined,
        include_supplier: true,
      }),
  });

  const { data: suppliers = [] } = useQuery({
    queryKey: ["suppliers"],
    queryFn: () => suppliersApi.getAll({ active_only: true }),
  });

  const categories = Array.from(
    new Set(
      products
        .map((p) => p.category)
        .filter((c): c is string => c !== null && c !== undefined)
    )
  );

  const createMutation = useMutation({
    mutationFn: (data: CreateProductRequest) => productsApi.create(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["products"] });
      setIsAddOpen(false);
      toast.success("Product created successfully");
    },
    onError: (error: any) => {
      toast.error(
        isApiError(error) ? error.response.data.detail : "Failed to create product"
      );
    },
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, data }: { id: number; data: UpdateProductRequest }) =>
      productsApi.update(id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["products"] });
      setEditingProduct(null);
      toast.success("Product updated successfully");
    },
    onError: (error: any) => {
      toast.error(
        isApiError(error) ? error.response.data.detail : "Failed to update product"
      );
    },
  });

  const updatePriceMutation = useMutation({
    mutationFn: ({ id, price }: { id: number; price: number }) =>
      productsApi.updatePrice(id, price),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["products"] });
      setEditingPrice(null);
      toast.success("Price updated");
    },
    onError: (error: any) => {
      toast.error(
        isApiError(error) ? error.response.data.detail : "Failed to update price"
      );
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => productsApi.delete(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["products"] });
      setDeletingProduct(null);
      toast.success("Product deleted successfully");
    },
    onError: (error: any) => {
      toast.error(
        isApiError(error) ? error.response.data.detail : "Failed to delete product"
      );
    },
  });

  return (
    <div className="space-y-6 animate-fadeIn">
      {/* ── Page Header ──────────────────────── */}
      <div className="flex flex-col gap-1 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-violet-500/15">
              <Package className="h-4 w-4 text-violet-300" />
            </div>
            <h1 className="text-2xl font-bold text-white tracking-tight">Products</h1>
          </div>
          <p className="text-sm text-slate-400">Manage your product catalog</p>
        </div>
        <Button onClick={() => setIsAddOpen(true)} className="mt-3 sm:mt-0">
          <Plus className="mr-2 h-4 w-4" />
          Add Product
        </Button>
      </div>

      {/* ── Filters ──────────────────────────── */}
      <div className="flex flex-col gap-3 sm:flex-row">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
          <Input
            placeholder="Search by SKU or name…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="pl-10"
          />
          {search && (
            <button
              onClick={() => setSearch("")}
              className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-500 hover:text-slate-300 transition-colors"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          )}
        </div>
        <div className="relative">
          <Tag className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
          <select
            className="appearance-none h-10 w-full sm:w-48 rounded-xl border border-white/10 bg-white/5 pl-9 pr-8 text-sm text-white backdrop-blur-sm transition-all duration-200 focus:outline-none focus:ring-2 focus:ring-indigo-500/50 focus:border-indigo-500/60"
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
          >
            <option value="" className="bg-[hsl(222,47%,13%)]">All Categories</option>
            {categories.map((cat) => (
              <option key={cat} value={cat} className="bg-[hsl(222,47%,13%)]">
                {cat}
              </option>
            ))}
          </select>
          <ChevronDown className="pointer-events-none absolute right-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-500" />
        </div>
      </div>

      {/* ── Table ────────────────────────────── */}
      <div className="rounded-2xl border border-white/8 bg-white/4 backdrop-blur-sm overflow-hidden shadow-xl shadow-black/20">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-white/8 bg-white/3">
                <th className="px-5 py-3.5 text-left text-[10px] font-semibold uppercase tracking-widest text-slate-500">SKU</th>
                <th className="px-5 py-3.5 text-left text-[10px] font-semibold uppercase tracking-widest text-slate-500">Name</th>
                <th className="px-5 py-3.5 text-left text-[10px] font-semibold uppercase tracking-widest text-slate-500">Category</th>
                <th className="px-5 py-3.5 text-left text-[10px] font-semibold uppercase tracking-widest text-slate-500">Supplier</th>
                <th className="px-5 py-3.5 text-left text-[10px] font-semibold uppercase tracking-widest text-slate-500">Price</th>
                <th className="px-5 py-3.5 text-right text-[10px] font-semibold uppercase tracking-widest text-slate-500">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/5">
              {isLoading ? (
                [...Array(4)].map((_, i) => (
                  <tr key={i}>
                    {[...Array(6)].map((_, j) => (
                      <td key={j} className="px-5 py-4">
                        <div className="skeleton h-4 rounded" style={{ width: `${60 + Math.random() * 40}%` }} />
                      </td>
                    ))}
                  </tr>
                ))
              ) : products.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-16 text-center">
                    <Package className="mx-auto mb-3 h-10 w-10 text-slate-700" />
                    <p className="text-sm font-medium text-slate-400">No products found</p>
                    <p className="mt-1 text-xs text-slate-600">Add your first product to get started</p>
                  </td>
                </tr>
              ) : (
                products.map((product) => (
                  <tr
                    key={product.id}
                    className="group transition-colors duration-150 hover:bg-white/3"
                  >
                    <td className="px-5 py-4">
                      <code className={`rounded-lg px-2 py-0.5 text-xs font-mono ring-1 ${isDark
                        ? 'bg-indigo-500/10 text-indigo-300 ring-indigo-500/20'
                        : 'bg-indigo-50 text-indigo-600 ring-indigo-200/60'
                        }`}>
                        {product.sku}
                      </code>
                    </td>
                    <td className="px-5 py-4 font-medium text-white">{product.name}</td>
                    <td className="px-5 py-4">
                      {product.category ? (
                        <Badge variant="outline">{product.category}</Badge>
                      ) : (
                        <span className="text-slate-600">—</span>
                      )}
                    </td>
                    <td className="px-5 py-4 text-slate-400">{product.supplier?.name || "—"}</td>
                    <td className="px-5 py-4">
                      {editingPrice?.id === product.id ? (
                        <div className="flex items-center gap-2">
                          <Input
                            type="number"
                            step="0.01"
                            value={editingPrice.price}
                            onChange={(e) =>
                              setEditingPrice({
                                ...editingPrice,
                                price: parseFloat(e.target.value),
                              })
                            }
                            className="w-24 h-8 text-xs"
                          />
                          <Button
                            size="sm"
                            onClick={() =>
                              updatePriceMutation.mutate({
                                id: editingPrice.id,
                                price: editingPrice.price,
                              })
                            }
                            disabled={updatePriceMutation.isPending}
                          >
                            Save
                          </Button>
                          <Button size="sm" variant="ghost" onClick={() => setEditingPrice(null)}>
                            <X className="h-3 w-3" />
                          </Button>
                        </div>
                      ) : (
                        <button
                          onClick={() =>
                            setEditingPrice({ id: product.id, price: product.unit_price })
                          }
                          className="group/price flex items-center gap-1.5 rounded-lg border border-white/8 bg-white/3 px-2.5 py-1 text-sm font-medium text-white transition-all duration-200 hover:bg-white/8 hover:border-white/15"
                        >
                          {formatCurrency(product.unit_price, product.currency)}
                          <DollarSign className="h-3 w-3 text-slate-500 transition-colors group-hover/price:text-indigo-400" />
                        </button>
                      )}
                    </td>
                    <td className="px-5 py-4">
                      <div className="flex items-center justify-end gap-1">
                        <button
                          onClick={() => setEditingProduct(product)}
                          className="rounded-lg p-1.5 text-slate-500 transition-all duration-200 hover:bg-indigo-500/15 hover:text-indigo-300"
                          title="Edit"
                        >
                          <Pencil className="h-3.5 w-3.5" />
                        </button>
                        <button
                          onClick={() => setDeletingProduct(product)}
                          className="rounded-lg p-1.5 text-slate-500 transition-all duration-200 hover:bg-rose-500/15 hover:text-rose-400"
                          title="Delete"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
        {products.length > 0 && (
          <div className="border-t border-white/8 px-5 py-3 text-xs text-slate-600">
            {products.length} product{products.length !== 1 ? 's' : ''} total
          </div>
        )}
      </div>

      {/* ── Add/Edit Dialog ────────────────── */}
      <ProductDialog
        product={editingProduct}
        suppliers={suppliers}
        open={isAddOpen || !!editingProduct}
        onClose={() => {
          setIsAddOpen(false);
          setEditingProduct(null);
        }}
        onSubmit={(data) => {
          const cleanData = {
            ...data,
            weight: data.weight === 0 ? undefined : data.weight,
            dimensions: data.dimensions || undefined,
            description: data.description || undefined,
            category: data.category || undefined,
          };
          if (editingProduct) {
            updateMutation.mutate({ id: editingProduct.id, data: cleanData });
          } else {
            createMutation.mutate(cleanData);
          }
        }}
        isSubmitting={createMutation.isPending || updateMutation.isPending}
      />

      {/* ── Delete Confirmation ─────────────── */}
      <Dialog open={!!deletingProduct} onOpenChange={() => setDeletingProduct(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Delete Product</DialogTitle>
          </DialogHeader>
          <div className="flex items-start gap-3 rounded-xl bg-rose-500/10 border border-rose-500/20 p-4 mt-1">
            <Trash2 className="h-4 w-4 shrink-0 text-rose-400 mt-0.5" />
            <p className="text-sm text-slate-300">
              Are you sure you want to delete{" "}
              <span className="font-semibold text-white">{deletingProduct?.name}</span>?{" "}
              This will also delete any associated inventory records.
            </p>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setDeletingProduct(null)}>
              Cancel
            </Button>
            <Button
              variant="destructive"
              onClick={() => deletingProduct && deleteMutation.mutate(deletingProduct.id)}
              disabled={deleteMutation.isPending}
            >
              {deleteMutation.isPending ? "Deleting…" : "Delete Product"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}

// ── Product Form Dialog ───────────────────────────────────────────────────────

interface ProductDialogProps {
  product: Product | null;
  suppliers: any[];
  open: boolean;
  onClose: () => void;
  onSubmit: (data: ProductForm) => void;
  isSubmitting: boolean;
}

function ProductDialog({
  product,
  suppliers,
  open,
  onClose,
  onSubmit,
  isSubmitting,
}: ProductDialogProps) {
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<ProductForm>({
    resolver: zodResolver(productSchema),
    values: product
      ? {
        sku: product.sku,
        name: product.name,
        description: product.description || undefined,
        category: product.category || undefined,
        unit_price: product.unit_price,
        currency: product.currency,
        weight: product.weight || undefined,
        dimensions: product.dimensions || undefined,
        supplier_id: product.supplier_id,
      }
      : undefined,
  });

  const handleClose = () => {
    reset();
    onClose();
  };

  return (
    <Dialog open={open} onOpenChange={handleClose}>
      <DialogContent className="max-w-2xl">
        <DialogClose onClick={handleClose} />
        <DialogHeader>
          <DialogTitle>{product ? "Edit Product" : "Add New Product"}</DialogTitle>
        </DialogHeader>

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div>
              <Label htmlFor="sku">SKU *</Label>
              <Input id="sku" {...register("sku")} disabled={isSubmitting} placeholder="e.g. PROD-001" />
              {errors.sku && <p className="mt-1 text-xs text-rose-400">{errors.sku.message}</p>}
            </div>
            <div>
              <Label htmlFor="supplier_id">Supplier *</Label>
              <div className="relative">
                <select
                  id="supplier_id"
                  {...register("supplier_id")}
                  disabled={isSubmitting}
                  className="appearance-none h-10 w-full rounded-xl border border-white/10 bg-white/5 px-4 pr-8 text-sm text-white backdrop-blur-sm transition-all duration-200 focus:outline-none focus:ring-2 focus:ring-indigo-500/50 focus:border-indigo-500/60"
                >
                  <option value="" className="bg-[hsl(222,47%,13%)]">Select supplier…</option>
                  {suppliers.map((s) => (
                    <option key={s.id} value={s.id} className="bg-[hsl(222,47%,13%)]">
                      {s.name}
                    </option>
                  ))}
                </select>
                <ChevronDown className="pointer-events-none absolute right-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-500" />
              </div>
              {errors.supplier_id && (
                <p className="mt-1 text-xs text-rose-400">{errors.supplier_id.message}</p>
              )}
            </div>
          </div>

          <div>
            <Label htmlFor="name">Name *</Label>
            <Input id="name" {...register("name")} disabled={isSubmitting} placeholder="Product name" />
            {errors.name && <p className="mt-1 text-xs text-rose-400">{errors.name.message}</p>}
          </div>

          <div>
            <Label htmlFor="description">Description</Label>
            <Input id="description" {...register("description")} disabled={isSubmitting} placeholder="Optional description" />
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <Label htmlFor="category">Category</Label>
              <Input id="category" {...register("category")} disabled={isSubmitting} placeholder="e.g. Electronics" />
            </div>
            <div>
              <Label htmlFor="unit_price">Unit Price *</Label>
              <Input
                id="unit_price"
                type="number"
                step="0.01"
                {...register("unit_price")}
                disabled={isSubmitting}
                placeholder="0.00"
              />
              {errors.unit_price && (
                <p className="mt-1 text-xs text-rose-400">{errors.unit_price.message}</p>
              )}
            </div>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <Label htmlFor="weight">Weight (kg)</Label>
              <Input id="weight" type="number" step="0.01" {...register("weight")} disabled={isSubmitting} placeholder="0.00" />
            </div>
            <div>
              <Label htmlFor="dimensions">Dimensions</Label>
              <Input id="dimensions" placeholder="e.g., 10x5x3 cm" {...register("dimensions")} disabled={isSubmitting} />
            </div>
          </div>

          <DialogFooter>
            <Button type="button" variant="outline" onClick={handleClose} disabled={isSubmitting}>
              Cancel
            </Button>
            <Button type="submit" disabled={isSubmitting}>
              {isSubmitting ? "Saving…" : product ? "Update Product" : "Create Product"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
