/**
 * Dashboard Page
 *
 * Main landing page after login.
 * Shows live inventory KPIs, low-stock alerts, and quick navigation.
 */

import { useAuth } from '@/hooks/use-auth';
import { useTheme } from '@/hooks/use-theme';
import { useQuery } from '@tanstack/react-query';
import { inventoryApi } from '@/api/inventory';
import { suppliersApi } from '@/api/suppliers';
import { productsApi } from '@/api/products';
import {
  Package,
  Warehouse,
  TrendingUp,
  Boxes,
  ArrowUpRight,
  Activity,
  AlertTriangle,
  CheckCircle2,
  BarChart3,
} from 'lucide-react';

export function DashboardPage() {
  const { user } = useAuth();
  const { isDark } = useTheme();

  // ── Live data queries ──────────────────────────────────────
  const { data: products = [] } = useQuery({
    queryKey: ['products'],
    queryFn: () => productsApi.getAll(),
  });

  const { data: inventorySummary } = useQuery({
    queryKey: ['inventory-summary'],
    queryFn: () => inventoryApi.getValue(),
  });

  const { data: suppliers = [] } = useQuery({
    queryKey: ['suppliers'],
    queryFn: () => suppliersApi.getAll(),
  });

  const { data: lowStockItems = [] } = useQuery({
    queryKey: ['low-stock'],
    queryFn: () => inventoryApi.getLowStock(),
  });

  const activeSuppliers = suppliers.filter((s) => s.is_active).length;
  const totalValue = inventorySummary?.total_value ?? 0;

  const statCards = [
    {
      label: 'Total Products',
      value: products.length.toString(),
      sub: `${products.length > 0 ? `across ${new Set(products.map(p => p.category).filter(Boolean)).size} categories` : 'Start adding products'}`,
      icon: Package,
      color: 'from-indigo-500 to-violet-600',
      glow: 'shadow-indigo-500/20',
      iconBg: isDark ? 'bg-indigo-500/15 text-indigo-300' : 'bg-indigo-100 text-indigo-600',
      href: '/products',
    },
    {
      label: 'Inventory Value',
      value: `$${totalValue.toLocaleString('en-US', { minimumFractionDigits: 0, maximumFractionDigits: 0 })}`,
      sub: `${inventorySummary?.total_quantity?.toLocaleString() ?? 0} total units in stock`,
      icon: TrendingUp,
      color: 'from-emerald-500 to-teal-600',
      glow: 'shadow-emerald-500/20',
      iconBg: isDark ? 'bg-emerald-500/15 text-emerald-300' : 'bg-emerald-100 text-emerald-600',
      href: '/inventory',
    },
    {
      label: 'Low Stock Items',
      value: lowStockItems.length.toString(),
      sub: lowStockItems.length > 0 ? 'Below reorder point — action needed' : 'All items above reorder point',
      icon: Activity,
      color: 'from-amber-500 to-orange-600',
      glow: 'shadow-amber-500/20',
      iconBg: isDark ? 'bg-amber-500/15 text-amber-300' : 'bg-amber-100 text-amber-600',
      href: '/inventory',
    },
    {
      label: 'Active Suppliers',
      value: `${activeSuppliers}`,
      sub: `${suppliers.length} total · ${suppliers.length - activeSuppliers} inactive`,
      icon: Boxes,
      color: 'from-sky-500 to-blue-600',
      glow: 'shadow-sky-500/20',
      iconBg: isDark ? 'bg-sky-500/15 text-sky-300' : 'bg-sky-100 text-sky-600',
      href: '/suppliers',
    },
  ];

  const greeting = () => {
    const h = new Date().getHours();
    if (h < 12) return 'Good morning';
    if (h < 18) return 'Good afternoon';
    return 'Good evening';
  };

  return (
    <div className="space-y-8 animate-fadeIn">
      {/* Header */}
      <div className="flex flex-col gap-1">
        <p className={`text-sm font-medium ${isDark ? 'text-slate-500' : 'text-slate-400'}`}>{greeting()},</p>
        <h1 className={`text-3xl font-bold tracking-tight ${isDark ? 'text-white' : 'text-slate-900'}`}>
          {user?.full_name || user?.email?.split('@')[0]}
        </h1>
        <p className={`text-sm ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>
          Here's what's happening with your inventory today.
        </p>
      </div>

      {/* KPI Cards */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {statCards.map((card) => (
          <a
            key={card.label}
            href={card.href}
            className={`group relative overflow-hidden rounded-2xl border p-5 backdrop-blur-sm transition-all duration-300 hover:shadow-xl ${isDark
              ? 'border-white/8 bg-white/4 hover:bg-white/6 hover:border-white/12'
              : 'border-slate-200 bg-white hover:bg-slate-50 hover:border-slate-300 shadow-sm'
              }`}
          >
            {/* Background gradient blob */}
            <div className={`pointer-events-none absolute -right-6 -top-6 h-24 w-24 rounded-full bg-gradient-to-br ${card.color} opacity-10 blur-2xl transition-opacity duration-300 group-hover:opacity-20`} />

            <div className="flex items-start justify-between">
              <div className={`flex h-10 w-10 items-center justify-center rounded-xl ${card.iconBg}`}>
                <card.icon className="h-5 w-5" />
              </div>
              <ArrowUpRight className={`h-4 w-4 transition-all duration-200 group-hover:-translate-y-0.5 group-hover:translate-x-0.5 ${isDark ? 'text-slate-600 group-hover:text-slate-400' : 'text-slate-300 group-hover:text-slate-500'}`} />
            </div>

            <div className="mt-4">
              <p className={`text-2xl font-bold animate-countUp ${isDark ? 'text-white' : 'text-slate-900'}`}>{card.value}</p>
              <p className={`mt-1 text-xs font-semibold uppercase tracking-wider ${isDark ? 'text-slate-500' : 'text-slate-400'}`}>{card.label}</p>
              <p className={`mt-0.5 text-xs ${isDark ? 'text-slate-600' : 'text-slate-400'}`}>{card.sub}</p>
            </div>
          </a>
        ))}
      </div>

      {/* Low Stock Alerts section */}
      {lowStockItems.length > 0 && (
        <div className={`rounded-2xl border backdrop-blur-sm overflow-hidden transition-colors duration-300 ${isDark ? 'border-white/8 bg-white/4' : 'border-slate-200 bg-white shadow-sm'}`}>
          <div className={`flex items-center gap-3 border-b px-6 py-4 ${isDark ? 'border-white/8' : 'border-slate-100'}`}>
            <div className="flex h-6 w-6 items-center justify-center rounded-lg bg-amber-500/15">
              <AlertTriangle className="h-3.5 w-3.5 text-amber-400" />
            </div>
            <h2 className={`text-sm font-semibold ${isDark ? 'text-white' : 'text-slate-900'}`}>Low Stock Alerts</h2>
            <span className="rounded-full bg-amber-500/15 px-2.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-amber-400 ring-1 ring-amber-500/25">
              {lowStockItems.length} item{lowStockItems.length > 1 ? 's' : ''}
            </span>
          </div>
          <div className="divide-y divide-white/5">
            {lowStockItems.slice(0, 5).map((item) => (
              <div key={item.id} className={`flex items-center gap-4 px-6 py-3 transition-colors ${isDark ? 'hover:bg-white/3' : 'hover:bg-slate-50'}`}>
                <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-amber-500/10">
                  <Package className="h-4 w-4 text-amber-400" />
                </div>
                <div className="flex-1 min-w-0">
                  <p className={`text-sm font-medium truncate ${isDark ? 'text-white' : 'text-slate-900'}`}>{item.product?.name ?? `Product #${item.product_id}`}</p>
                  <p className={`text-xs ${isDark ? 'text-slate-500' : 'text-slate-400'}`}>
                    {item.product?.sku} · {item.warehouse_location}
                  </p>
                </div>
                <div className="text-right">
                  <p className="text-sm font-bold text-amber-400">{item.available_quantity} left</p>
                  <p className={`text-xs ${isDark ? 'text-slate-500' : 'text-slate-400'}`}>Reorder at {item.reorder_point}</p>
                </div>
              </div>
            ))}
          </div>
          {lowStockItems.length > 5 && (
            <div className={`border-t px-6 py-3 text-center ${isDark ? 'border-white/8' : 'border-slate-100'}`}>
              <a href="/inventory" className="text-xs font-medium text-indigo-400 hover:text-indigo-300 transition-colors">
                View all {lowStockItems.length} low stock items →
              </a>
            </div>
          )}
        </div>
      )}

      {/* All Good indicator when no low stock */}
      {lowStockItems.length === 0 && products.length > 0 && (
        <div className={`rounded-2xl border backdrop-blur-sm p-6 flex items-center gap-4 transition-colors duration-300 ${isDark ? 'border-emerald-500/20 bg-emerald-500/5' : 'border-emerald-400/30 bg-emerald-50 shadow-sm shadow-emerald-100'}`}>
          <div className={`flex h-10 w-10 items-center justify-center rounded-xl ${isDark ? 'bg-emerald-500/15' : 'bg-emerald-100'}`}>
            <CheckCircle2 className={`h-5 w-5 ${isDark ? 'text-emerald-400' : 'text-emerald-600'}`} />
          </div>
          <div>
            <p className={`text-sm font-semibold ${isDark ? 'text-emerald-300' : 'text-emerald-800'}`}>All inventory levels are healthy</p>
            <p className={`text-xs ${isDark ? 'text-emerald-400/60' : 'text-emerald-700/70'}`}>No items below reorder point. Your supply chain is running smoothly.</p>
          </div>
        </div>
      )}

      {/* Session / Tenant info */}
      <div className={`rounded-2xl border backdrop-blur-sm overflow-hidden transition-colors duration-300 ${isDark ? 'border-white/8 bg-white/4' : 'border-slate-200 bg-white shadow-sm'}`}>
        <div className={`flex items-center gap-3 border-b px-6 py-4 ${isDark ? 'border-white/8' : 'border-slate-100'}`}>
          <div className="h-2 w-2 rounded-full bg-emerald-400 shadow-sm shadow-emerald-400"></div>
          <h2 className={`text-sm font-semibold ${isDark ? 'text-white' : 'text-slate-900'}`}>Session Information</h2>
          <span className={`ml-auto rounded-full px-2.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider ${isDark ? 'bg-emerald-500/15 text-emerald-300 ring-1 ring-emerald-500/25' : 'bg-emerald-100 text-emerald-700 ring-1 ring-emerald-200'}`}>
            Active
          </span>
        </div>

        <div className={`grid grid-cols-1 gap-0 sm:grid-cols-3 divide-y sm:divide-y-0 sm:divide-x ${isDark ? 'divide-white/8' : 'divide-slate-100'}`}>
          {[
            { label: 'Logged in as', value: user?.email },
            { label: 'Role', value: user?.role?.replace('_', ' '), capitalize: true },
            { label: 'Tenant ID', value: `#${user?.tenant_id}` },
          ].map((item) => (
            <div key={item.label} className="px-6 py-4">
              <p className={`text-[10px] font-semibold uppercase tracking-wider ${isDark ? 'text-slate-500' : 'text-slate-400'}`}>{item.label}</p>
              <p className={`mt-1 text-sm font-medium ${isDark ? 'text-white' : 'text-slate-900'} ${item.capitalize ? 'capitalize' : ''}`}>
                {item.value}
              </p>
            </div>
          ))}
        </div>
      </div>

      {/* Quick nav */}
      <div>
        <p className={`mb-3 text-xs font-semibold uppercase tracking-widest ${isDark ? 'text-slate-600' : 'text-slate-400'}`}>Quick Access</p>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {[
            { label: 'Suppliers', icon: Boxes, href: '/suppliers', color: 'indigo' },
            { label: 'Products', icon: Package, href: '/products', color: 'violet' },
            { label: 'Inventory', icon: Warehouse, href: '/inventory', color: 'emerald' },
            { label: 'Reports', icon: BarChart3, href: '/reports', color: 'amber' },
          ].map((item) => (
            <a
              key={item.label}
              href={item.href}
              className={`group flex items-center gap-3 rounded-xl border px-4 py-3 text-sm font-medium transition-all duration-200 ${isDark
                ? 'border-white/8 bg-white/3 text-slate-300 hover:bg-white/7 hover:text-white hover:border-white/15'
                : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50 hover:text-slate-900 hover:border-slate-300 shadow-sm'
                }`}
            >
              <item.icon className={`h-4 w-4 transition-colors duration-200 ${isDark ? 'text-slate-500 group-hover:text-indigo-400' : 'text-slate-500 group-hover:text-indigo-600'}`} />
              {item.label}
              <ArrowUpRight className="ml-auto h-3.5 w-3.5 opacity-0 transition-all duration-200 group-hover:opacity-60" />
            </a>
          ))}
        </div>
      </div>
    </div>
  );
}
