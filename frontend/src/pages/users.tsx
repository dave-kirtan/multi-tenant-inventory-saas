/**
 * Users Page
 *
 * User management for Admins:
 * - View all users in tenant
 * - Change user roles
 * - Activate / Deactivate users
 * - Delete users
 */

import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import {
    Users as UsersIcon,
    Shield,
    ShieldCheck,
    ShieldAlert,
    Eye,
    Trash2,
    UserPlus,
    Mail,
    Lock,
    User as UserIcon,
} from 'lucide-react';
import { usersApi, type UserListResponse } from '@/api/users';
import type { User, UserRole } from '@/lib/types';
import { useAuth } from '@/hooks/use-auth';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Input } from '@/components/ui/input';
import {
    Dialog,
    DialogContent,
    DialogHeader,
    DialogTitle,
    DialogFooter,
} from '@/components/ui/dialog';
import { isApiError } from '@/lib/api-client';
import { toast } from 'sonner';

const ROLES: { value: UserRole; label: string; icon: any; color: string }[] = [
    { value: 'viewer', label: 'Viewer', icon: Eye, color: 'outline' },
    { value: 'manager', label: 'Manager', icon: Shield, color: 'info' },
    { value: 'admin', label: 'Admin', icon: ShieldCheck, color: 'warning' },
    { value: 'super_admin', label: 'Super Admin', icon: ShieldAlert, color: 'destructive' },
];

function roleBadgeVariant(role: string): 'outline' | 'info' | 'warning' | 'destructive' {
    switch (role) {
        case 'super_admin': return 'destructive';
        case 'admin': return 'warning';
        case 'manager': return 'info';
        default: return 'outline';
    }
}

export function UsersPage() {
    const queryClient = useQueryClient();
    const { user: currentUser } = useAuth();
    const isSuperAdmin = currentUser?.role === 'super_admin';
    const [changingRole, setChangingRole] = useState<User | null>(null);
    const [deletingUser, setDeletingUser] = useState<User | null>(null);
    const [addingMember, setAddingMember] = useState(false);
    const [newMember, setNewMember] = useState({ email: '', full_name: '', password: '', role: 'viewer' as UserRole });
    const [addError, setAddError] = useState<string | null>(null);

    // Fetch users — super admin sees all, admin sees own tenant
    const { data, isLoading } = useQuery<UserListResponse>({
        queryKey: ['users', isSuperAdmin],
        queryFn: () =>
            isSuperAdmin ? usersApi.getAllCrossTenant({ limit: 200 }) : usersApi.getAll({ limit: 200 }),
    });

    const users = data?.users ?? [];

    // Toggle active
    const toggleActiveMutation = useMutation({
        mutationFn: ({ id, isActive }: { id: number; isActive: boolean }) =>
            isActive ? usersApi.deactivate(id) : usersApi.activate(id),
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: ['users'] });
            toast.success('User status updated');
        },
        onError: (error: any) => {
            toast.error(isApiError(error) ? error.response.data.detail : 'Failed to update user');
        },
    });

    // Change role
    const changeRoleMutation = useMutation({
        mutationFn: ({ id, role }: { id: number; role: UserRole }) =>
            usersApi.changeRole(id, role),
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: ['users'] });
            setChangingRole(null);
            toast.success('User role updated');
        },
        onError: (error: any) => {
            toast.error(isApiError(error) ? error.response.data.detail : 'Failed to change role');
        },
    });

    // Delete
    const deleteMutation = useMutation({
        mutationFn: (id: number) => usersApi.delete(id),
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: ['users'] });
            setDeletingUser(null);
            toast.success('User deleted');
        },
        onError: (error: any) => {
            toast.error(isApiError(error) ? error.response.data.detail : 'Failed to delete user');
        },
    });

    // Add team member
    const addMemberMutation = useMutation({
        mutationFn: () =>
            usersApi.createUser({
                email: newMember.email,
                password: newMember.password,
                full_name: newMember.full_name || undefined,
                role: newMember.role,
                tenant_id: currentUser!.tenant_id,
            }),
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: ['users'] });
            setAddingMember(false);
            setNewMember({ email: '', full_name: '', password: '', role: 'viewer' });
            setAddError(null);
            toast.success('Team member added');
        },
        onError: (error: any) => {
            setAddError(isApiError(error) ? error.response.data.detail : 'Failed to add team member');
        },
    });

    const activeCount = users.filter((u) => u.is_active).length;

    return (
        <div className="space-y-6 animate-fadeIn">
            {/* Header */}
            <div className="flex items-start justify-between">
                <div>
                    <div className="flex items-center gap-2 mb-1">
                        <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-violet-500/15">
                            <UsersIcon className="h-4 w-4 text-violet-300" />
                        </div>
                        <h1 className="text-2xl font-bold text-white tracking-tight">Users</h1>
                    </div>
                    <p className="text-sm text-slate-400">
                        {isSuperAdmin ? 'All platform users (cross-tenant)' : 'Manage users in your organisation'}
                        {users.length > 0 && (
                            <span className="ml-2 text-slate-600">
                                · {activeCount} active / {users.length} total
                            </span>
                        )}
                    </p>
                </div>
                <Button onClick={() => { setAddingMember(true); setAddError(null); }} className="gap-2">
                    <UserPlus className="h-4 w-4" />
                    Add Team Member
                </Button>
            </div>

            {/* Stats row */}
            <div className="grid gap-3 grid-cols-2 sm:grid-cols-4">
                {ROLES.map((r) => {
                    const count = users.filter((u) => u.role === r.value).length;
                    return (
                        <div
                            key={r.value}
                            className="rounded-xl border border-white/8 bg-white/4 px-4 py-3 backdrop-blur-sm"
                        >
                            <p className="text-xl font-bold text-white">{count}</p>
                            <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-500 mt-0.5">
                                {r.label}s
                            </p>
                        </div>
                    );
                })}
            </div>

            {/* Table */}
            <div className="rounded-2xl border border-white/8 bg-white/4 backdrop-blur-sm overflow-hidden shadow-xl shadow-black/20">
                <div className="overflow-x-auto">
                    <table className="w-full text-sm">
                        <thead>
                            <tr className="border-b border-white/8 bg-white/3">
                                {['User', 'Email', 'Role', 'Status', 'Joined', 'Last Login', 'Actions'].map((h) => (
                                    <th
                                        key={h}
                                        className={`px-5 py-3.5 text-[10px] font-semibold uppercase tracking-widest text-slate-500 ${h === 'Actions' ? 'text-right' : 'text-left'
                                            }`}
                                    >
                                        {h}
                                    </th>
                                ))}
                            </tr>
                        </thead>
                        <tbody className="divide-y divide-white/5">
                            {isLoading ? (
                                [...Array(4)].map((_, i) => (
                                    <tr key={i}>
                                        {[...Array(7)].map((_, j) => (
                                            <td key={j} className="px-5 py-4">
                                                <div
                                                    className="skeleton h-4 rounded"
                                                    style={{ width: `${50 + Math.random() * 50}%` }}
                                                />
                                            </td>
                                        ))}
                                    </tr>
                                ))
                            ) : users.length === 0 ? (
                                <tr>
                                    <td colSpan={7} className="py-16 text-center">
                                        <UsersIcon className="mx-auto mb-3 h-10 w-10 text-slate-700" />
                                        <p className="text-sm font-medium text-slate-400">No users found</p>
                                    </td>
                                </tr>
                            ) : (
                                users.map((user) => {
                                    const isSelf = user.id === currentUser?.id;
                                    return (
                                        <tr
                                            key={user.id}
                                            className={`group transition-colors duration-150 hover:bg-white/3 ${isSelf ? 'bg-indigo-500/3' : ''
                                                }`}
                                        >
                                            <td className="px-5 py-4">
                                                <div className="flex items-center gap-3">
                                                    <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-indigo-500 to-violet-600 text-xs font-bold text-white">
                                                        {(user.full_name || user.email)
                                                            .split(' ')
                                                            .slice(0, 2)
                                                            .map((w) => w[0])
                                                            .join('')
                                                            .toUpperCase()}
                                                    </div>
                                                    <div>
                                                        <p className="font-medium text-white">
                                                            {user.full_name || '—'}
                                                            {isSelf && (
                                                                <span className="ml-1.5 text-[10px] text-indigo-400">(you)</span>
                                                            )}
                                                        </p>
                                                        {isSuperAdmin && (
                                                            <p className="text-[10px] text-slate-600">Tenant #{user.tenant_id}</p>
                                                        )}
                                                    </div>
                                                </div>
                                            </td>
                                            <td className="px-5 py-4 text-slate-400">{user.email}</td>
                                            <td className="px-5 py-4">
                                                <Badge variant={roleBadgeVariant(user.role)}>
                                                    {user.role.replace('_', ' ')}
                                                </Badge>
                                            </td>
                                            <td className="px-5 py-4">
                                                {!isSelf ? (
                                                    <button
                                                        onClick={() =>
                                                            toggleActiveMutation.mutate({
                                                                id: user.id,
                                                                isActive: user.is_active,
                                                            })
                                                        }
                                                        disabled={toggleActiveMutation.isPending}
                                                        className="transition-all duration-200 hover:opacity-80 active:scale-95"
                                                    >
                                                        <Badge variant={user.is_active ? 'success' : 'outline'}>
                                                            <span
                                                                className={`status-dot ${user.is_active ? 'bg-emerald-400' : 'bg-slate-500'
                                                                    }`}
                                                            />
                                                            {user.is_active ? 'Active' : 'Inactive'}
                                                        </Badge>
                                                    </button>
                                                ) : (
                                                    <Badge variant="success">
                                                        <span className="status-dot bg-emerald-400" />
                                                        Active
                                                    </Badge>
                                                )}
                                            </td>
                                            <td className="px-5 py-4 text-xs text-slate-500">
                                                {new Date(user.created_at).toLocaleDateString()}
                                            </td>
                                            <td className="px-5 py-4 text-xs text-slate-500">
                                                {user.last_login
                                                    ? new Date(user.last_login).toLocaleDateString()
                                                    : '—'}
                                            </td>
                                            <td className="px-5 py-4">
                                                {!isSelf && (
                                                    <div className="flex items-center justify-end gap-1">
                                                        <button
                                                            onClick={() => setChangingRole(user)}
                                                            className="rounded-lg p-1.5 text-slate-500 transition-all duration-200 hover:bg-indigo-500/15 hover:text-indigo-300"
                                                            title="Change role"
                                                        >
                                                            <Shield className="h-3.5 w-3.5" />
                                                        </button>
                                                        <button
                                                            onClick={() => setDeletingUser(user)}
                                                            className="rounded-lg p-1.5 text-slate-500 transition-all duration-200 hover:bg-rose-500/15 hover:text-rose-400"
                                                            title="Delete"
                                                        >
                                                            <Trash2 className="h-3.5 w-3.5" />
                                                        </button>
                                                    </div>
                                                )}
                                            </td>
                                        </tr>
                                    );
                                })
                            )}
                        </tbody>
                    </table>
                </div>
                {users.length > 0 && (
                    <div className="border-t border-white/8 px-5 py-3 text-xs text-slate-600">
                        {data?.total ?? users.length} user{users.length !== 1 ? 's' : ''} total
                    </div>
                )}
            </div>

            {/* ── Change Role Dialog ────────────── */}
            <Dialog open={!!changingRole} onOpenChange={() => setChangingRole(null)}>
                <DialogContent>
                    <DialogHeader>
                        <DialogTitle>Change Role</DialogTitle>
                    </DialogHeader>
                    <p className="text-sm text-slate-400 mb-4">
                        Select a new role for{' '}
                        <span className="font-semibold text-white">
                            {changingRole?.full_name || changingRole?.email}
                        </span>
                    </p>
                    <div className="grid grid-cols-2 gap-2">
                        {ROLES.filter((r) => {
                            // Can't assign role higher than own
                            const hierarchy: Record<string, number> = {
                                viewer: 1,
                                manager: 2,
                                admin: 3,
                                super_admin: 4,
                            };
                            return hierarchy[r.value] <= hierarchy[currentUser?.role ?? 'viewer'];
                        }).map((r) => (
                            <button
                                key={r.value}
                                onClick={() =>
                                    changingRole &&
                                    changeRoleMutation.mutate({ id: changingRole.id, role: r.value })
                                }
                                disabled={changingRole?.role === r.value || changeRoleMutation.isPending}
                                className={`flex items-center gap-2.5 rounded-xl border px-4 py-3 text-sm font-medium transition-all duration-200 disabled:opacity-40 ${changingRole?.role === r.value
                                    ? 'border-indigo-500/40 bg-indigo-500/15 text-indigo-200'
                                    : 'border-white/10 bg-white/3 text-slate-400 hover:bg-white/6 hover:text-white'
                                    }`}
                            >
                                <r.icon className="h-4 w-4" />
                                {r.label}
                                {changingRole?.role === r.value && (
                                    <span className="ml-auto text-[10px] text-indigo-400">current</span>
                                )}
                            </button>
                        ))}
                    </div>
                    <DialogFooter>
                        <Button variant="outline" onClick={() => setChangingRole(null)}>
                            Cancel
                        </Button>
                    </DialogFooter>
                </DialogContent>
            </Dialog>

            {/* ── Delete Confirmation ──────────── */}
            <Dialog open={!!deletingUser} onOpenChange={() => setDeletingUser(null)}>
                <DialogContent>
                    <DialogHeader>
                        <DialogTitle>Delete User</DialogTitle>
                    </DialogHeader>
                    <div className="flex items-start gap-3 rounded-xl bg-rose-500/10 border border-rose-500/20 p-4 mt-1">
                        <Trash2 className="h-4 w-4 shrink-0 text-rose-400 mt-0.5" />
                        <p className="text-sm text-slate-300">
                            Permanently delete{' '}
                            <span className="font-semibold text-white">
                                {deletingUser?.full_name || deletingUser?.email}
                            </span>
                            ? This action cannot be undone.
                        </p>
                    </div>
                    <DialogFooter>
                        <Button variant="outline" onClick={() => setDeletingUser(null)}>
                            Cancel
                        </Button>
                        <Button
                            variant="destructive"
                            onClick={() => deletingUser && deleteMutation.mutate(deletingUser.id)}
                            disabled={deleteMutation.isPending}
                        >
                            {deleteMutation.isPending ? 'Deleting…' : 'Delete User'}
                        </Button>
                    </DialogFooter>
                </DialogContent>
            </Dialog>

            {/* ── Add Team Member Dialog ────────── */}
            <Dialog open={addingMember} onOpenChange={() => { setAddingMember(false); setAddError(null); }}>
                <DialogContent>
                    <DialogHeader>
                        <DialogTitle>Add Team Member</DialogTitle>
                    </DialogHeader>
                    <p className="text-sm text-slate-400 mb-4">
                        Invite a new user to your organization. They'll be able to log in immediately.
                    </p>

                    {addError && (
                        <div className="flex items-start gap-3 rounded-xl bg-rose-500/10 border border-rose-500/20 p-3.5 mb-3">
                            <p className="text-sm text-rose-300">{addError}</p>
                        </div>
                    )}

                    <div className="space-y-4">
                        {/* Full name */}
                        <div>
                            <label className="block text-xs font-semibold uppercase tracking-wider text-slate-500 mb-1.5">Full Name</label>
                            <div className="relative">
                                <UserIcon className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
                                <Input
                                    placeholder="Jane Doe"
                                    className="pl-10"
                                    value={newMember.full_name}
                                    onChange={(e) => setNewMember({ ...newMember, full_name: e.target.value })}
                                />
                            </div>
                        </div>

                        {/* Email */}
                        <div>
                            <label className="block text-xs font-semibold uppercase tracking-wider text-slate-500 mb-1.5">Email</label>
                            <div className="relative">
                                <Mail className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
                                <Input
                                    type="email"
                                    placeholder="user@company.com"
                                    className="pl-10"
                                    value={newMember.email}
                                    onChange={(e) => setNewMember({ ...newMember, email: e.target.value })}
                                />
                            </div>
                        </div>

                        {/* Password */}
                        <div>
                            <label className="block text-xs font-semibold uppercase tracking-wider text-slate-500 mb-1.5">Password</label>
                            <div className="relative">
                                <Lock className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
                                <Input
                                    type="password"
                                    placeholder="••••••••"
                                    className="pl-10"
                                    value={newMember.password}
                                    onChange={(e) => setNewMember({ ...newMember, password: e.target.value })}
                                />
                            </div>
                            <p className="mt-1 text-[11px] text-slate-600">
                                Min 8 chars · uppercase · lowercase · digit · special char
                            </p>
                        </div>

                        {/* Role */}
                        <div>
                            <label className="block text-xs font-semibold uppercase tracking-wider text-slate-500 mb-1.5">Role</label>
                            <div className="grid grid-cols-3 gap-2">
                                {ROLES.filter((r) => {
                                    const hierarchy: Record<string, number> = { viewer: 1, manager: 2, admin: 3, super_admin: 4 };
                                    return r.value !== 'super_admin' && hierarchy[r.value] <= hierarchy[currentUser?.role ?? 'viewer'];
                                }).map((r) => (
                                    <button
                                        key={r.value}
                                        type="button"
                                        onClick={() => setNewMember({ ...newMember, role: r.value })}
                                        className={`flex items-center gap-2 rounded-xl border px-3 py-2.5 text-xs font-medium transition-all duration-200 ${newMember.role === r.value
                                                ? 'border-indigo-500/40 bg-indigo-500/15 text-indigo-200'
                                                : 'border-white/10 bg-white/3 text-slate-400 hover:bg-white/6 hover:text-white'
                                            }`}
                                    >
                                        <r.icon className="h-3.5 w-3.5" />
                                        {r.label}
                                    </button>
                                ))}
                            </div>
                        </div>
                    </div>

                    <DialogFooter>
                        <Button variant="outline" onClick={() => { setAddingMember(false); setAddError(null); }}>
                            Cancel
                        </Button>
                        <Button
                            onClick={() => addMemberMutation.mutate()}
                            disabled={!newMember.email || !newMember.password || addMemberMutation.isPending}
                        >
                            {addMemberMutation.isPending ? 'Adding…' : 'Add Member'}
                        </Button>
                    </DialogFooter>
                </DialogContent>
            </Dialog>
        </div>
    );
}
