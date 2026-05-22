/**
 * Reports Page
 *
 * - Generate inventory report (background task via Celery)
 * - Poll task status and display results
 * - Display report data: summary, low-stock items, category/supplier breakdowns
 * - Manual low-stock check trigger
 */

import { useState } from 'react';
import { useMutation } from '@tanstack/react-query';
import {
    FileText,
    Play,
    Loader2,
    CheckCircle2,
    XCircle,
    AlertTriangle,
    BarChart3,
    Package,
    Boxes,
    TrendingDown,
    DollarSign,
    RefreshCw,
} from 'lucide-react';
import { tasksApi, type TaskAccepted } from '@/api/tasks';
import type { TaskStatus, InventoryReport } from '@/lib/types';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { formatCurrency } from '@/lib/utils';
import { isApiError } from '@/lib/api-client';
import { toast } from 'sonner';

type ReportState =
    | { step: 'idle' }
    | { step: 'polling'; jobId: string; status: TaskStatus | null }
    | { step: 'done'; report: InventoryReport }
    | { step: 'error'; message: string };

export function ReportsPage() {
    const [state, setState] = useState<ReportState>({ step: 'idle' });
    const [lowStockState, setLowStockState] = useState<'idle' | 'running' | 'done' | 'error'>('idle');

    // Generate report
    const generateMutation = useMutation({
        mutationFn: () => tasksApi.generateInventoryReport(),
        onSuccess: async (accepted: TaskAccepted) => {
            setState({ step: 'polling', jobId: accepted.job_id, status: null });
            try {
                const result = await tasksApi.pollUntilComplete<InventoryReport>(
                    accepted.job_id,
                    (taskStatus) => {
                        setState((prev) =>
                            prev.step === 'polling' ? { ...prev, status: taskStatus } : prev
                        );
                    }
                );
                setState({ step: 'done', report: result });
                toast.success('Report generated successfully');
            } catch (err: any) {
                setState({ step: 'error', message: err.message || 'Report generation failed' });
                toast.error('Report generation failed');
            }
        },
        onError: (error: any) => {
            const msg = isApiError(error) ? error.response.data.detail : 'Failed to start report';
            setState({ step: 'error', message: msg });
            toast.error(msg);
        },
    });

    // Low stock check
    const lowStockMutation = useMutation({
        mutationFn: () => tasksApi.triggerLowStockCheck(),
        onSuccess: async (accepted: TaskAccepted) => {
            setLowStockState('running');
            try {
                await tasksApi.pollUntilComplete(accepted.job_id);
                setLowStockState('done');
                toast.success('Low stock check completed');
            } catch {
                setLowStockState('error');
                toast.error('Low stock check failed');
            }
        },
        onError: (error: any) => {
            setLowStockState('error');
            toast.error(isApiError(error) ? error.response.data.detail : 'Failed to start low stock check');
        },
    });

    const isPolling = state.step === 'polling';
    const report = state.step === 'done' ? state.report : null;

    return (
        <div className="space-y-6 animate-fadeIn">
            {/* Header */}
            <div className="flex flex-col gap-1 sm:flex-row sm:items-center sm:justify-between">
                <div>
                    <div className="flex items-center gap-2 mb-1">
                        <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-amber-500/15">
                            <FileText className="h-4 w-4 text-amber-300" />
                        </div>
                        <h1 className="text-2xl font-bold text-white tracking-tight">Reports</h1>
                    </div>
                    <p className="text-sm text-slate-400">Generate and view inventory reports</p>
                </div>
            </div>

            {/* Action Cards */}
            <div className="grid gap-4 sm:grid-cols-2">
                {/* Generate Report Card */}
                <div className="rounded-2xl border border-white/8 bg-white/4 backdrop-blur-sm p-6 space-y-4">
                    <div className="flex items-center gap-3">
                        <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-500/15">
                            <BarChart3 className="h-5 w-5 text-indigo-300" />
                        </div>
                        <div>
                            <h2 className="text-sm font-semibold text-white">Inventory Report</h2>
                            <p className="text-xs text-slate-500">Full breakdown of stock, categories, and suppliers</p>
                        </div>
                    </div>

                    {isPolling && (
                        <div className="flex items-center gap-3 rounded-xl bg-indigo-500/10 border border-indigo-500/20 px-4 py-3">
                            <Loader2 className="h-4 w-4 text-indigo-400 animate-spin" />
                            <div>
                                <p className="text-sm text-indigo-200 font-medium">Generating report…</p>
                                <p className="text-xs text-slate-500 mt-0.5">
                                    Status: {state.status?.status || 'PENDING'}
                                    {state.status?.progress && (
                                        <> · {state.status.progress.current}/{state.status.progress.total}</>
                                    )}
                                </p>
                            </div>
                        </div>
                    )}

                    {state.step === 'error' && (
                        <div className="flex items-start gap-3 rounded-xl bg-rose-500/10 border border-rose-500/20 px-4 py-3">
                            <XCircle className="h-4 w-4 text-rose-400 shrink-0 mt-0.5" />
                            <p className="text-sm text-rose-300">{state.message}</p>
                        </div>
                    )}

                    <Button
                        onClick={() => generateMutation.mutate()}
                        disabled={generateMutation.isPending || isPolling}
                    >
                        {isPolling ? (
                            <><Loader2 className="mr-2 h-4 w-4 animate-spin" /> Generating…</>
                        ) : (
                            <><Play className="mr-2 h-4 w-4" /> Generate Report</>
                        )}
                    </Button>
                </div>

                {/* Low Stock Check Card */}
                <div className="rounded-2xl border border-white/8 bg-white/4 backdrop-blur-sm p-6 space-y-4">
                    <div className="flex items-center gap-3">
                        <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-amber-500/15">
                            <AlertTriangle className="h-5 w-5 text-amber-300" />
                        </div>
                        <div>
                            <h2 className="text-sm font-semibold text-white">Low Stock Check</h2>
                            <p className="text-xs text-slate-500">Scan inventory for items below reorder point</p>
                        </div>
                    </div>

                    {lowStockState === 'running' && (
                        <div className="flex items-center gap-3 rounded-xl bg-amber-500/10 border border-amber-500/20 px-4 py-3">
                            <Loader2 className="h-4 w-4 text-amber-400 animate-spin" />
                            <p className="text-sm text-amber-200 font-medium">Scanning inventory…</p>
                        </div>
                    )}

                    {lowStockState === 'done' && (
                        <div className="flex items-center gap-3 rounded-xl bg-emerald-500/10 border border-emerald-500/20 px-4 py-3">
                            <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                            <p className="text-sm text-emerald-200 font-medium">Check completed</p>
                        </div>
                    )}

                    {lowStockState === 'error' && (
                        <div className="flex items-center gap-3 rounded-xl bg-rose-500/10 border border-rose-500/20 px-4 py-3">
                            <XCircle className="h-4 w-4 text-rose-400" />
                            <p className="text-sm text-rose-300">Low stock check failed</p>
                        </div>
                    )}

                    <Button
                        variant="outline"
                        onClick={() => {
                            setLowStockState('running');
                            lowStockMutation.mutate();
                        }}
                        disabled={lowStockMutation.isPending || lowStockState === 'running'}
                    >
                        {lowStockState === 'running' ? (
                            <><Loader2 className="mr-2 h-4 w-4 animate-spin" /> Scanning…</>
                        ) : (
                            <><RefreshCw className="mr-2 h-4 w-4" /> Run Check</>
                        )}
                    </Button>
                </div>
            </div>

            {/* ── Report Results ───────────────────────── */}
            {report && (
                <div className="space-y-6 animate-slideUp">
                    {/* Report Header */}
                    <div className="flex items-center justify-between">
                        <div>
                            <h2 className="text-lg font-semibold text-white">Report Results</h2>
                            <p className="text-xs text-slate-500">
                                Tenant: {report.tenant} · Generated:{' '}
                                {new Date(report.generated_at).toLocaleString()}
                            </p>
                        </div>
                        <Badge variant="success">
                            <CheckCircle2 className="h-3 w-3 mr-1" /> Complete
                        </Badge>
                    </div>

                    {/* Summary Stats */}
                    <div className="grid gap-4 sm:grid-cols-4">
                        {[
                            {
                                label: 'Total Products',
                                value: String(report.summary.total_products),
                                icon: Package,
                                iconBg: 'bg-indigo-500/15 text-indigo-300',
                            },
                            {
                                label: 'Total Units',
                                value: String(report.summary.total_units),
                                icon: BarChart3,
                                iconBg: 'bg-sky-500/15 text-sky-300',
                            },
                            {
                                label: 'Inventory Value',
                                value: formatCurrency(report.summary.total_inventory_value),
                                icon: DollarSign,
                                iconBg: 'bg-emerald-500/15 text-emerald-300',
                            },
                            {
                                label: 'Low Stock Items',
                                value: String(report.summary.low_stock_count),
                                icon: TrendingDown,
                                iconBg: 'bg-amber-500/15 text-amber-300',
                            },
                        ].map((card) => (
                            <div
                                key={card.label}
                                className="rounded-xl border border-white/8 bg-white/4 p-4 backdrop-blur-sm"
                            >
                                <div className={`flex h-9 w-9 items-center justify-center rounded-xl ${card.iconBg} mb-3`}>
                                    <card.icon className="h-4 w-4" />
                                </div>
                                <p className="text-xl font-bold text-white">{card.value}</p>
                                <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-500 mt-0.5">
                                    {card.label}
                                </p>
                            </div>
                        ))}
                    </div>

                    {/* Low Stock Items */}
                    {report.low_stock_items.length > 0 && (
                        <div className="rounded-2xl border border-white/8 bg-white/4 backdrop-blur-sm overflow-hidden">
                            <div className="flex items-center gap-2 border-b border-white/8 px-5 py-3.5">
                                <AlertTriangle className="h-4 w-4 text-amber-400" />
                                <h3 className="text-sm font-semibold text-white">Low Stock Items</h3>
                                <Badge variant="warning" className="ml-auto">
                                    {report.low_stock_items.length}
                                </Badge>
                            </div>
                            <div className="overflow-x-auto">
                                <table className="w-full text-sm">
                                    <thead>
                                        <tr className="border-b border-white/8 bg-white/3">
                                            {['SKU', 'Name', 'Available', 'Reorder Point'].map((h) => (
                                                <th
                                                    key={h}
                                                    className="px-5 py-3 text-[10px] font-semibold uppercase tracking-widest text-slate-500 text-left"
                                                >
                                                    {h}
                                                </th>
                                            ))}
                                        </tr>
                                    </thead>
                                    <tbody className="divide-y divide-white/5">
                                        {report.low_stock_items.map((item) => (
                                            <tr key={item.sku} className="hover:bg-white/3 transition-colors">
                                                <td className="px-5 py-3">
                                                    <code className="rounded-lg bg-indigo-500/10 px-2 py-0.5 text-xs font-mono text-indigo-300 ring-1 ring-indigo-500/20">
                                                        {item.sku}
                                                    </code>
                                                </td>
                                                <td className="px-5 py-3 text-white font-medium">{item.name}</td>
                                                <td className="px-5 py-3">
                                                    <span className="font-semibold text-amber-300">{item.available}</span>
                                                </td>
                                                <td className="px-5 py-3 text-slate-400">{item.reorder_point}</td>
                                            </tr>
                                        ))}
                                    </tbody>
                                </table>
                            </div>
                        </div>
                    )}

                    {/* Breakdowns */}
                    <div className="grid gap-4 lg:grid-cols-2">
                        {/* Category Breakdown */}
                        <div className="rounded-2xl border border-white/8 bg-white/4 backdrop-blur-sm overflow-hidden">
                            <div className="flex items-center gap-2 border-b border-white/8 px-5 py-3.5">
                                <Package className="h-4 w-4 text-indigo-400" />
                                <h3 className="text-sm font-semibold text-white">By Category</h3>
                            </div>
                            {report.category_breakdown.length === 0 ? (
                                <div className="px-5 py-8 text-center text-sm text-slate-500">No category data</div>
                            ) : (
                                <div className="divide-y divide-white/5">
                                    {report.category_breakdown.map((cat) => (
                                        <div
                                            key={cat.category}
                                            className="flex items-center justify-between px-5 py-3 hover:bg-white/3 transition-colors"
                                        >
                                            <div>
                                                <p className="text-sm font-medium text-white">{cat.category || 'Uncategorized'}</p>
                                                <p className="text-xs text-slate-500">{cat.product_count} products</p>
                                            </div>
                                            <p className="text-sm font-semibold text-white">
                                                {formatCurrency(cat.total_value)}
                                            </p>
                                        </div>
                                    ))}
                                </div>
                            )}
                        </div>

                        {/* Supplier Breakdown */}
                        <div className="rounded-2xl border border-white/8 bg-white/4 backdrop-blur-sm overflow-hidden">
                            <div className="flex items-center gap-2 border-b border-white/8 px-5 py-3.5">
                                <Boxes className="h-4 w-4 text-sky-400" />
                                <h3 className="text-sm font-semibold text-white">By Supplier</h3>
                            </div>
                            {report.supplier_breakdown.length === 0 ? (
                                <div className="px-5 py-8 text-center text-sm text-slate-500">No supplier data</div>
                            ) : (
                                <div className="divide-y divide-white/5">
                                    {report.supplier_breakdown.map((sup) => (
                                        <div
                                            key={sup.supplier}
                                            className="flex items-center justify-between px-5 py-3 hover:bg-white/3 transition-colors"
                                        >
                                            <div>
                                                <p className="text-sm font-medium text-white">{sup.supplier}</p>
                                                <p className="text-xs text-slate-500">{sup.product_count} products</p>
                                            </div>
                                            <p className="text-sm font-semibold text-white">
                                                {formatCurrency(sup.total_value)}
                                            </p>
                                        </div>
                                    ))}
                                </div>
                            )}
                        </div>
                    </div>
                </div>
            )}

            {/* Empty state when no report */}
            {state.step === 'idle' && (
                <div className="rounded-2xl border border-dashed border-white/10 bg-white/2 py-16 text-center">
                    <FileText className="mx-auto mb-4 h-12 w-12 text-slate-700" />
                    <p className="text-sm font-medium text-slate-400">No report generated yet</p>
                    <p className="mt-1 text-xs text-slate-600">
                        Click "Generate Report" to create a full inventory analysis
                    </p>
                </div>
            )}
        </div>
    );
}
