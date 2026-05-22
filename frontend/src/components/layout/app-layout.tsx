/**
 * App Layout — Sidebar + content area with theme toggle
 */

import { ReactNode, useState, useRef, useEffect } from 'react';
import { Link, useNavigate } from '@tanstack/react-router';
import { useAuth } from '@/hooks/use-auth';
import { useTheme } from '@/hooks/use-theme';
import { useQuery } from '@tanstack/react-query';
import { inventoryApi } from '@/api/inventory';
import {
  LayoutDashboard,
  Package,
  Warehouse,
  Users,
  FileText,
  LogOut,
  Boxes,
  ChevronRight,
  Bell,
  Sun,
  Moon,
  Shield,
  AlertTriangle,
} from 'lucide-react';

interface AppLayoutProps {
  children: ReactNode;
}

export function AppLayout({ children }: AppLayoutProps) {
  const { user, logout } = useAuth();
  const { toggleTheme, isDark } = useTheme();
  const navigate = useNavigate();
  const [notifOpen, setNotifOpen] = useState(false);
  const notifRef = useRef<HTMLDivElement>(null);

  // Fetch low stock items for notifications
  const { data: lowStockItems = [] } = useQuery({
    queryKey: ['low-stock-notifications'],
    queryFn: () => inventoryApi.getLowStock(),
    refetchInterval: 60_000, // auto-refresh every 60s
  });

  // Close dropdown when clicking outside
  useEffect(() => {
    function handleClickOutside(e: MouseEvent) {
      if (notifRef.current && !notifRef.current.contains(e.target as Node)) {
        setNotifOpen(false);
      }
    }
    if (notifOpen) {
      document.addEventListener('mousedown', handleClickOutside);
    }
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, [notifOpen]);

  const handleLogout = async () => {
    await logout();
    window.location.href = '/login';
  };

  const navigation = [
    { name: 'Dashboard', href: '/dashboard', icon: LayoutDashboard },
    { name: 'Suppliers', href: '/suppliers', icon: Boxes },
    { name: 'Products', href: '/products', icon: Package },
    { name: 'Inventory', href: '/inventory', icon: Warehouse },
    { name: 'Reports', href: '/reports', icon: FileText },
    ...(user?.role === 'admin' || user?.role === 'super_admin'
      ? [{ name: 'Users', href: '/users', icon: Users }]
      : []),
  ];

  // Role badge color mapping
  const roleBadgeStyle: Record<string, string> = {
    super_admin: isDark
      ? 'bg-violet-500/20 text-violet-300 ring-1 ring-violet-500/30'
      : 'bg-violet-100 text-violet-700 ring-1 ring-violet-200',
    admin: isDark
      ? 'bg-indigo-500/20 text-indigo-300 ring-1 ring-indigo-500/30'
      : 'bg-indigo-100 text-indigo-700 ring-1 ring-indigo-200',
    manager: isDark
      ? 'bg-sky-500/20 text-sky-300 ring-1 ring-sky-500/30'
      : 'bg-sky-100 text-sky-700 ring-1 ring-sky-200',
    viewer: isDark
      ? 'bg-slate-500/20 text-slate-300 ring-1 ring-slate-500/30'
      : 'bg-slate-100 text-slate-600 ring-1 ring-slate-200',
  };
  const roleStyle = roleBadgeStyle[user?.role ?? ''] ?? roleBadgeStyle.viewer;

  // Avatar initials
  const initials = (user?.full_name || user?.email || '?')
    .split(' ')
    .slice(0, 2)
    .map((w) => w[0])
    .join('')
    .toUpperCase();

  const alertCount = lowStockItems.length;

  return (
    <div className={`flex h-screen overflow-hidden transition-colors duration-300 ${isDark ? 'bg-[hsl(222,47%,11%)]' : 'bg-[hsl(220,20%,97%)]'}`}>
      {/* ─── Sidebar ─────────────────────────────────────────── */}
      <aside className={`flex w-64 shrink-0 flex-col sidebar-bg border-r transition-colors duration-300 ${isDark ? 'border-white/6' : 'border-slate-200'}`}>
        {/* Logo */}
        <div className={`flex h-16 items-center gap-3 px-6 border-b transition-colors duration-300 ${isDark ? 'border-white/6' : 'border-slate-200'}`}>
          <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-500 to-violet-600 shadow-lg shadow-indigo-500/30">
            <Shield className="h-4 w-4 text-white" />
          </div>
          <div className="flex flex-col">
            <span className={`text-sm font-bold tracking-tight ${isDark ? 'text-white' : 'text-slate-900'}`}>GridStock</span>
            <span className={`text-[10px] tracking-wider uppercase font-medium ${isDark ? 'text-slate-500' : 'text-slate-400'}`}>Inventory Platform</span>
          </div>
        </div>

        {/* Nav */}
        <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-0.5">
          <p className={`px-3 mb-3 text-[10px] font-semibold uppercase tracking-widest ${isDark ? 'text-slate-600' : 'text-slate-400'}`}>
            Navigation
          </p>
          {navigation.map((item) => (
            <Link
              key={item.href}
              to={item.href}
              className={`group flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm transition-all duration-200 ${isDark ? 'text-slate-400 hover:bg-white/6 hover:text-white' : 'text-slate-500 hover:bg-slate-100 hover:text-slate-900'}`}
              activeProps={{
                className: isDark
                  ? 'group flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm bg-indigo-500/15 text-indigo-300 font-medium ring-1 ring-indigo-500/20 shadow-sm transition-all duration-200'
                  : 'group flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm bg-indigo-50 text-indigo-700 font-medium ring-1 ring-indigo-200 shadow-sm transition-all duration-200',
              }}
            >
              <item.icon className="h-4.5 w-4.5 shrink-0 transition-transform duration-200 group-hover:scale-110" style={{ width: '18px', height: '18px' }} />
              <span className="flex-1">{item.name}</span>
              <ChevronRight className="h-3 w-3 opacity-0 -translate-x-1 transition-all duration-200 group-hover:opacity-40 group-hover:translate-x-0" />
            </Link>
          ))}
        </nav>

        {/* User section */}
        <div className={`border-t p-3 transition-colors duration-300 ${isDark ? 'border-white/6' : 'border-slate-200'}`}>
          <div className={`flex items-center gap-3 rounded-xl p-2.5 transition-colors duration-200 ${isDark ? 'hover:bg-white/5' : 'hover:bg-slate-100'}`}>
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-indigo-500 to-violet-600 text-xs font-bold text-white shadow-sm">
              {initials}
            </div>
            <div className="min-w-0 flex-1">
              <p className={`truncate text-xs font-medium ${isDark ? 'text-white' : 'text-slate-900'}`}>
                {user?.full_name || user?.email}
              </p>
              <span className={`inline-block mt-0.5 rounded-full px-1.5 py-0.5 text-[10px] font-medium capitalize ${roleStyle}`}>
                {user?.role?.replace('_', ' ')}
              </span>
            </div>
            <button
              onClick={handleLogout}
              title="Logout"
              className={`shrink-0 rounded-lg p-1.5 transition-all duration-200 ${isDark ? 'text-slate-500 hover:text-rose-400 hover:bg-rose-500/10' : 'text-slate-400 hover:text-rose-600 hover:bg-rose-50'}`}
            >
              <LogOut className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      </aside>

      {/* ─── Main Content ─────────────────────────────────────── */}
      <div className="flex flex-1 flex-col overflow-hidden">
        {/* Top bar */}
        <header className={`flex h-16 shrink-0 items-center justify-between border-b px-6 transition-colors duration-300 ${isDark ? 'border-white/6 bg-[hsl(222,47%,12%)]' : 'border-slate-200 bg-white'}`}>
          <div className="flex items-center gap-2">
            <div className="h-1 w-1 rounded-full bg-emerald-400 shadow-sm shadow-emerald-400/50"></div>
            <span className={`text-xs font-medium ${isDark ? 'text-slate-500' : 'text-slate-400'}`}>System Online</span>
          </div>

          <div className="flex items-center gap-3">
            {/* Theme toggle */}
            <button
              onClick={toggleTheme}
              className={`relative rounded-xl p-2 transition-all duration-200 ${isDark ? 'text-slate-400 hover:text-amber-300 hover:bg-amber-500/10' : 'text-slate-400 hover:text-indigo-600 hover:bg-indigo-50'}`}
              title={`Switch to ${isDark ? 'light' : 'dark'} mode`}
            >
              {isDark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>

            {/* ─── Notification Bell ──────────────────────── */}
            <div className="relative" ref={notifRef}>
              <button
                onClick={() => setNotifOpen(!notifOpen)}
                className={`relative rounded-xl p-2 transition-all duration-200 ${isDark ? 'text-slate-400 hover:text-white hover:bg-white/8' : 'text-slate-400 hover:text-slate-700 hover:bg-slate-100'}`}
                title="Low stock alerts"
              >
                <Bell className="h-4 w-4" />
                {alertCount > 0 && (
                  <span className={`absolute top-1 right-1 flex h-4 w-4 items-center justify-center rounded-full bg-amber-500 text-[9px] font-bold text-white ring-2 ${isDark ? 'ring-[hsl(222,47%,12%)]' : 'ring-white'}`}>
                    {alertCount > 9 ? '9+' : alertCount}
                  </span>
                )}
              </button>

              {/* Dropdown */}
              {notifOpen && (
                <div className={`absolute right-0 top-full mt-2 w-80 rounded-2xl border shadow-2xl z-50 overflow-hidden ${isDark
                  ? 'border-white/10 bg-[hsl(222,47%,13%)] shadow-black/40'
                  : 'border-slate-200 bg-white shadow-slate-200/60'
                  }`}>
                  {/* Header */}
                  <div className={`flex items-center justify-between px-4 py-3 border-b ${isDark ? 'border-white/8' : 'border-slate-100'}`}>
                    <div className="flex items-center gap-2">
                      <AlertTriangle className={`h-4 w-4 ${isDark ? 'text-amber-400' : 'text-amber-500'}`} />
                      <span className={`text-sm font-semibold ${isDark ? 'text-white' : 'text-slate-900'}`}>Low Stock Alerts</span>
                    </div>
                    {alertCount > 0 && (
                      <span className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${isDark ? 'bg-amber-500/15 text-amber-300' : 'bg-amber-100 text-amber-700'}`}>
                        {alertCount}
                      </span>
                    )}
                  </div>

                  {/* Alert list */}
                  <div className="max-h-72 overflow-y-auto">
                    {alertCount === 0 ? (
                      <div className="py-10 text-center">
                        <Package className={`mx-auto mb-2 h-8 w-8 ${isDark ? 'text-slate-700' : 'text-slate-300'}`} />
                        <p className={`text-sm font-medium ${isDark ? 'text-slate-500' : 'text-slate-400'}`}>All stock levels healthy</p>
                        <p className={`mt-0.5 text-xs ${isDark ? 'text-slate-600' : 'text-slate-400'}`}>No items below reorder point</p>
                      </div>
                    ) : (
                      lowStockItems.map((item) => (
                        <div
                          key={item.id}
                          className={`flex items-start gap-3 px-4 py-3 transition-colors duration-150 ${isDark ? 'hover:bg-white/4' : 'hover:bg-slate-50'} ${isDark ? 'border-b border-white/5 last:border-b-0' : 'border-b border-slate-50 last:border-b-0'}`}
                        >
                          <div className={`mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg ${isDark ? 'bg-amber-500/15' : 'bg-amber-100'}`}>
                            <AlertTriangle className={`h-3.5 w-3.5 ${isDark ? 'text-amber-400' : 'text-amber-600'}`} />
                          </div>
                          <div className="min-w-0 flex-1">
                            <p className={`text-xs font-semibold truncate ${isDark ? 'text-white' : 'text-slate-900'}`}>
                              {item.product?.name ?? `Product #${item.product_id}`}
                            </p>
                            {item.product?.sku && (
                              <code className={`text-[10px] font-mono ${isDark ? 'text-slate-500' : 'text-slate-400'}`}>
                                {item.product.sku}
                              </code>
                            )}
                            <div className="mt-1 flex items-center gap-3">
                              <span className={`text-[10px] font-medium ${isDark ? 'text-slate-500' : 'text-slate-400'}`}>
                                Avail: <span className="text-amber-500 font-bold">{item.available_quantity}</span>
                              </span>
                              <span className={`text-[10px] font-medium ${isDark ? 'text-slate-600' : 'text-slate-400'}`}>
                                Reorder: {item.reorder_point}
                              </span>
                            </div>
                          </div>
                        </div>
                      ))
                    )}
                  </div>

                  {/* Footer */}
                  {alertCount > 0 && (
                    <div className={`border-t px-4 py-2.5 ${isDark ? 'border-white/8' : 'border-slate-100'}`}>
                      <button
                        onClick={() => { setNotifOpen(false); navigate({ to: '/inventory' }); }}
                        className={`w-full rounded-lg py-1.5 text-xs font-medium transition-colors ${isDark
                          ? 'text-indigo-300 hover:bg-indigo-500/10'
                          : 'text-indigo-600 hover:bg-indigo-50'
                          }`}
                      >
                        View all in Inventory →
                      </button>
                    </div>
                  )}
                </div>
              )}
            </div>

            <div className={`h-5 w-px ${isDark ? 'bg-white/10' : 'bg-slate-200'}`}></div>
            <div className="flex items-center gap-2">
              <div className="flex h-7 w-7 items-center justify-center rounded-full bg-gradient-to-br from-indigo-500 to-violet-600 text-[10px] font-bold text-white">
                {initials}
              </div>
              <div className="hidden sm:block">
                <p className={`text-xs font-medium ${isDark ? 'text-slate-200' : 'text-slate-700'}`}>{user?.full_name || user?.email}</p>
                <p className={`text-[10px] capitalize ${isDark ? 'text-slate-500' : 'text-slate-400'}`}>{user?.role?.replace('_', ' ')}</p>
              </div>
            </div>
          </div>
        </header>

        {/* Page content */}
        <main className="flex-1 overflow-auto p-6 lg:p-8 animate-fadeIn">
          {children}
        </main>
      </div>
    </div>
  );
}
