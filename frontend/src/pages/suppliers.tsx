/**
 * Suppliers Page
 *
 * Full CRUD for suppliers:
 * - List all suppliers in a table
 * - Add new supplier (modal form)
 * - Edit existing supplier (modal form)
 * - Delete supplier with confirmation
 * - Activate/Deactivate toggle
 * - Search filter
 */

import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import * as z from 'zod';
import { Plus, Pencil, Trash2, Search, Boxes, X, Building2 } from 'lucide-react';
import { suppliersApi, CreateSupplierRequest, UpdateSupplierRequest } from '@/api/suppliers';
import type { Supplier } from '@/lib/types';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Badge } from '@/components/ui/badge';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
  DialogClose,
} from '@/components/ui/dialog';
import { isApiError } from '@/lib/api-client';
import { toast } from 'sonner';

const supplierSchema = z.object({
  name: z.string().min(1, 'Name is required'),
  contact_person: z.string().optional(),
  email: z.string().email('Invalid email').or(z.literal('')).optional(),
  phone: z.string().optional(),
  address: z.string().optional(),
  tax_id: z.string().optional(),
  payment_terms: z.string().optional(),
});

type SupplierForm = z.infer<typeof supplierSchema>;

export function SuppliersPage() {
  const queryClient = useQueryClient();
  const [search, setSearch] = useState('');
  const [isAddOpen, setIsAddOpen] = useState(false);
  const [editingSupplier, setEditingSupplier] = useState<Supplier | null>(null);
  const [deletingSupplier, setDeletingSupplier] = useState<Supplier | null>(null);

  const { data: suppliers = [], isLoading } = useQuery({
    queryKey: ['suppliers', search],
    queryFn: () => suppliersApi.getAll({ search: search || undefined }),
  });

  const createMutation = useMutation({
    mutationFn: (data: CreateSupplierRequest) => suppliersApi.create(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['suppliers'] });
      setIsAddOpen(false);
      toast.success('Supplier created successfully');
    },
    onError: (error: any) => {
      if (isApiError(error)) toast.error(error.response.data.detail);
      else toast.error('Failed to create supplier');
    },
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, data }: { id: number; data: UpdateSupplierRequest }) =>
      suppliersApi.update(id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['suppliers'] });
      setEditingSupplier(null);
      toast.success('Supplier updated successfully');
    },
    onError: (error: any) => {
      if (isApiError(error)) toast.error(error.response.data.detail);
      else toast.error('Failed to update supplier');
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => suppliersApi.delete(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['suppliers'] });
      setDeletingSupplier(null);
      toast.success('Supplier deleted successfully');
    },
    onError: (error: any) => {
      if (isApiError(error)) toast.error(error.response.data.detail);
      else toast.error('Failed to delete supplier');
    },
  });

  const toggleActiveMutation = useMutation({
    mutationFn: ({ id, isActive }: { id: number; isActive: boolean }) =>
      isActive ? suppliersApi.deactivate(id) : suppliersApi.activate(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['suppliers'] });
      toast.success('Supplier status updated');
    },
  });

  const activeCount = suppliers.filter((s) => s.is_active).length;

  return (
    <div className="space-y-6 animate-fadeIn">
      {/* ── Header ────────────────────────────── */}
      <div className="flex flex-col gap-1 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-sky-500/15">
              <Boxes className="h-4 w-4 text-sky-300" />
            </div>
            <h1 className="text-2xl font-bold text-white tracking-tight">Suppliers</h1>
          </div>
          <p className="text-sm text-slate-400">
            Manage your supplier relationships
            {suppliers.length > 0 && (
              <span className="ml-2 text-slate-600">
                · {activeCount} active / {suppliers.length} total
              </span>
            )}
          </p>
        </div>
        <Button onClick={() => setIsAddOpen(true)} className="mt-3 sm:mt-0">
          <Plus className="mr-2 h-4 w-4" />
          Add Supplier
        </Button>
      </div>

      {/* ── Search ───────────────────────────── */}
      <div className="relative max-w-sm">
        <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
        <Input
          placeholder="Search suppliers…"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="pl-10"
        />
        {search && (
          <button
            onClick={() => setSearch('')}
            className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-500 hover:text-slate-300 transition-colors"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        )}
      </div>

      {/* ── Table ────────────────────────────── */}
      <div className="rounded-2xl border border-white/8 bg-white/4 backdrop-blur-sm overflow-hidden shadow-xl shadow-black/20">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-white/8 bg-white/3">
                {['Name', 'Contact', 'Email', 'Phone', 'Status', 'Actions'].map((h) => (
                  <th
                    key={h}
                    className={`px-5 py-3.5 text-[10px] font-semibold uppercase tracking-widest text-slate-500 ${h === 'Actions' ? 'text-right' : 'text-left'}`}
                  >
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-white/5">
              {isLoading ? (
                [...Array(3)].map((_, i) => (
                  <tr key={i}>
                    {[...Array(6)].map((_, j) => (
                      <td key={j} className="px-5 py-4">
                        <div className="skeleton h-4 rounded" style={{ width: `${50 + Math.random() * 50}%` }} />
                      </td>
                    ))}
                  </tr>
                ))
              ) : suppliers.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-16 text-center">
                    <Building2 className="mx-auto mb-3 h-10 w-10 text-slate-700" />
                    <p className="text-sm font-medium text-slate-400">No suppliers found</p>
                    <p className="mt-1 text-xs text-slate-600">Add your first supplier to get started</p>
                  </td>
                </tr>
              ) : (
                suppliers.map((supplier) => (
                  <tr
                    key={supplier.id}
                    className="group transition-colors duration-150 hover:bg-white/3"
                  >
                    <td className="px-5 py-4">
                      <div className="flex items-center gap-3">
                        <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-white/6 text-xs font-bold text-slate-300">
                          {supplier.name.charAt(0).toUpperCase()}
                        </div>
                        <span className="font-semibold text-white">{supplier.name}</span>
                      </div>
                    </td>
                    <td className="px-5 py-4 text-slate-400">{supplier.contact_person || '—'}</td>
                    <td className="px-5 py-4">
                      {supplier.email ? (
                        <a
                          href={`mailto:${supplier.email}`}
                          className="text-indigo-400 hover:text-indigo-300 transition-colors"
                        >
                          {supplier.email}
                        </a>
                      ) : (
                        <span className="text-slate-600">—</span>
                      )}
                    </td>
                    <td className="px-5 py-4 text-slate-400">{supplier.phone || '—'}</td>
                    <td className="px-5 py-4">
                      <button
                        onClick={() =>
                          toggleActiveMutation.mutate({
                            id: supplier.id,
                            isActive: supplier.is_active,
                          })
                        }
                        disabled={toggleActiveMutation.isPending}
                        className="transition-all duration-200 hover:opacity-80 active:scale-95"
                        title={`Click to ${supplier.is_active ? 'deactivate' : 'activate'}`}
                      >
                        <Badge variant={supplier.is_active ? 'success' : 'outline'}>
                          <span className={`status-dot ${supplier.is_active ? 'bg-emerald-400' : 'bg-slate-500'}`} />
                          {supplier.is_active ? 'Active' : 'Inactive'}
                        </Badge>
                      </button>
                    </td>
                    <td className="px-5 py-4">
                      <div className="flex items-center justify-end gap-1">
                        <button
                          onClick={() => setEditingSupplier(supplier)}
                          className="rounded-lg p-1.5 text-slate-500 transition-all duration-200 hover:bg-indigo-500/15 hover:text-indigo-300"
                          title="Edit"
                        >
                          <Pencil className="h-3.5 w-3.5" />
                        </button>
                        <button
                          onClick={() => setDeletingSupplier(supplier)}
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
        {suppliers.length > 0 && (
          <div className="border-t border-white/8 px-5 py-3 text-xs text-slate-600">
            {suppliers.length} supplier{suppliers.length !== 1 ? 's' : ''} total
          </div>
        )}
      </div>

      {/* ── Add/Edit Dialog ─────────────────── */}
      <SupplierDialog
        supplier={editingSupplier}
        open={isAddOpen || !!editingSupplier}
        onClose={() => {
          setIsAddOpen(false);
          setEditingSupplier(null);
        }}
        onSubmit={(data) => {
          if (editingSupplier) {
            updateMutation.mutate({ id: editingSupplier.id, data });
          } else {
            createMutation.mutate(data);
          }
        }}
        isSubmitting={createMutation.isPending || updateMutation.isPending}
      />

      {/* ── Delete Confirmation ─────────────── */}
      <Dialog open={!!deletingSupplier} onOpenChange={() => setDeletingSupplier(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Delete Supplier</DialogTitle>
          </DialogHeader>
          <div className="flex items-start gap-3 rounded-xl bg-rose-500/10 border border-rose-500/20 p-4 mt-1">
            <Trash2 className="h-4 w-4 shrink-0 text-rose-400 mt-0.5" />
            <p className="text-sm text-slate-300">
              Are you sure you want to delete{' '}
              <span className="font-semibold text-white">{deletingSupplier?.name}</span>?
              This action cannot be undone.
            </p>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setDeletingSupplier(null)}>
              Cancel
            </Button>
            <Button
              variant="destructive"
              onClick={() => deletingSupplier && deleteMutation.mutate(deletingSupplier.id)}
              disabled={deleteMutation.isPending}
            >
              {deleteMutation.isPending ? 'Deleting…' : 'Delete Supplier'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}

// ── Supplier Form Dialog ──────────────────────────────────────────────────────

interface SupplierDialogProps {
  supplier: Supplier | null;
  open: boolean;
  onClose: () => void;
  onSubmit: (data: SupplierForm) => void;
  isSubmitting: boolean;
}

function SupplierDialog({ supplier, open, onClose, onSubmit, isSubmitting }: SupplierDialogProps) {
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<SupplierForm>({
    resolver: zodResolver(supplierSchema),
    values: supplier
      ? {
        name: supplier.name,
        contact_person: supplier.contact_person || undefined,
        email: supplier.email || undefined,
        phone: supplier.phone || undefined,
        address: supplier.address || undefined,
        tax_id: (supplier as any).tax_id || undefined,
        payment_terms: (supplier as any).payment_terms || undefined,
      }
      : undefined,
  });

  const handleClose = () => {
    reset();
    onClose();
  };

  return (
    <Dialog open={open} onOpenChange={handleClose}>
      <DialogContent>
        <DialogClose onClick={handleClose} />
        <DialogHeader>
          <DialogTitle>{supplier ? 'Edit Supplier' : 'Add New Supplier'}</DialogTitle>
        </DialogHeader>

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          <div>
            <Label htmlFor="name">Company Name *</Label>
            <Input id="name" {...register('name')} disabled={isSubmitting} placeholder="e.g. Acme Corp" />
            {errors.name && <p className="mt-1 text-xs text-rose-400">{errors.name.message}</p>}
          </div>

          <div>
            <Label htmlFor="contact_person">Contact Person</Label>
            <Input id="contact_person" {...register('contact_person')} disabled={isSubmitting} placeholder="Full name" />
          </div>

          <div>
            <Label htmlFor="email">Email</Label>
            <Input id="email" type="email" {...register('email')} disabled={isSubmitting} placeholder="contact@company.com" />
            {errors.email && <p className="mt-1 text-xs text-rose-400">{errors.email.message}</p>}
          </div>

          <div>
            <Label htmlFor="phone">Phone</Label>
            <Input id="phone" {...register('phone')} disabled={isSubmitting} placeholder="+1 (555) 000-0000" />
          </div>

          <div>
            <Label htmlFor="address">Address</Label>
            <Input id="address" {...register('address')} disabled={isSubmitting} placeholder="Street, City, Country" />
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <Label htmlFor="tax_id">Tax ID</Label>
              <Input id="tax_id" {...register('tax_id')} disabled={isSubmitting} placeholder="e.g. XX-1234567" />
            </div>
            <div>
              <Label htmlFor="payment_terms">Payment Terms</Label>
              <Input id="payment_terms" {...register('payment_terms')} disabled={isSubmitting} placeholder="e.g. Net 30" />
            </div>
          </div>

          <DialogFooter>
            <Button type="button" variant="outline" onClick={handleClose} disabled={isSubmitting}>
              Cancel
            </Button>
            <Button type="submit" disabled={isSubmitting}>
              {isSubmitting ? 'Saving…' : supplier ? 'Update Supplier' : 'Create Supplier'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
