/**
 * Signup Page
 *
 * Self-service tenant registration:
 * - Company name → creates tenant
 * - Admin email + password → creates first admin user
 * - Auto-login on success → redirect to dashboard
 */

import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import * as z from "zod";
import { useNavigate, Link } from "@tanstack/react-router";
import { useAuth } from "@/hooks/use-auth";
import { authApi } from "@/api/auth";
import { Input } from "@/components/ui/input";
import { isApiError } from "@/lib/api-client";
import {
    Shield,
    Building2,
    Mail,
    Lock,
    User,
    ArrowRight,
    AlertCircle,
} from "lucide-react";

const signupSchema = z.object({
    company_name: z
        .string()
        .min(2, "Company name must be at least 2 characters")
        .max(100),
    admin_full_name: z.string().min(1, "Name is required").max(100),
    admin_email: z.string().email("Invalid email address"),
    admin_password: z
        .string()
        .min(8, "Password must be at least 8 characters")
        .regex(/[A-Z]/, "Must contain an uppercase letter")
        .regex(/[a-z]/, "Must contain a lowercase letter")
        .regex(/\d/, "Must contain a digit")
        .regex(/[!@#$%^&*(),.?":{}|<>]/, "Must contain a special character"),
});

type SignupForm = z.infer<typeof signupSchema>;

export function SignupPage() {
    const navigate = useNavigate();
    const { refreshUser } = useAuth();
    const [error, setError] = useState<string | null>(null);

    const {
        register,
        handleSubmit,
        formState: { errors, isSubmitting },
    } = useForm<SignupForm>({
        resolver: zodResolver(signupSchema),
    });

    const onSubmit = async (data: SignupForm) => {
        setError(null);
        try {
            await authApi.signup(data);
            await refreshUser();
            navigate({ to: "/dashboard" });
        } catch (err: any) {
            if (isApiError(err)) {
                setError(err.response.data.detail);
            } else {
                setError("An unexpected error occurred. Please try again.");
            }
        }
    };

    return (
        <div className="relative flex min-h-screen items-center justify-center overflow-hidden bg-[hsl(228,52%,7%)] px-4">
            {/* Background decorations */}
            <div className="pointer-events-none absolute inset-0 overflow-hidden">
                <div className="absolute -top-64 -right-64 h-[600px] w-[600px] rounded-full bg-indigo-600/10 blur-3xl" />
                <div className="absolute -bottom-48 -left-48 h-[500px] w-[500px] rounded-full bg-violet-600/10 blur-3xl" />
                <div className="absolute top-1/3 left-1/4 h-[300px] w-[300px] rounded-full bg-sky-600/5 blur-3xl" />
                <div
                    className="absolute inset-0 opacity-[0.04]"
                    style={{
                        backgroundImage: `linear-gradient(rgba(255,255,255,0.1) 1px, transparent 1px),
              linear-gradient(90deg, rgba(255,255,255,0.1) 1px, transparent 1px)`,
                        backgroundSize: "48px 48px",
                    }}
                />
            </div>

            <div className="relative w-full max-w-md animate-slideUp">
                {/* Logo area */}
                <div className="mb-8 flex flex-col items-center gap-3">
                    <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-gradient-to-br from-indigo-500 to-violet-600 shadow-2xl shadow-indigo-500/40 ring-1 ring-white/10">
                        <Shield className="h-8 w-8 text-white" />
                    </div>
                    <div className="text-center">
                        <h1 className="text-2xl font-bold text-white tracking-tight">
                            Create your account
                        </h1>
                        <p className="mt-1 text-sm text-slate-400">
                            Set up your organization on GridStock
                        </p>
                    </div>
                </div>

                {/* Card */}
                <div className="rounded-2xl border border-white/8 bg-white/4 backdrop-blur-xl p-8 shadow-2xl shadow-black/40">
                    <form onSubmit={handleSubmit(onSubmit)} className="space-y-5">
                        {/* Error alert */}
                        {error && (
                            <div className="flex items-start gap-3 rounded-xl bg-rose-500/10 border border-rose-500/20 p-3.5">
                                <AlertCircle className="h-4 w-4 shrink-0 text-rose-400 mt-0.5" />
                                <p className="text-sm text-rose-300">{error}</p>
                            </div>
                        )}

                        {/* Company name */}
                        <div>
                            <label
                                htmlFor="company_name"
                                className="block text-xs font-semibold uppercase tracking-wider text-slate-400 mb-1.5"
                            >
                                Company / Organization
                            </label>
                            <div className="relative">
                                <Building2 className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
                                <Input
                                    id="company_name"
                                    placeholder="Acme Corp"
                                    className="pl-10"
                                    {...register("company_name")}
                                    disabled={isSubmitting}
                                />
                            </div>
                            {errors.company_name && (
                                <p className="mt-1.5 text-xs text-rose-400">
                                    {errors.company_name.message}
                                </p>
                            )}
                        </div>

                        {/* Admin name */}
                        <div>
                            <label
                                htmlFor="admin_full_name"
                                className="block text-xs font-semibold uppercase tracking-wider text-slate-400 mb-1.5"
                            >
                                Your Name
                            </label>
                            <div className="relative">
                                <User className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
                                <Input
                                    id="admin_full_name"
                                    placeholder="Jane Doe"
                                    className="pl-10"
                                    {...register("admin_full_name")}
                                    disabled={isSubmitting}
                                />
                            </div>
                            {errors.admin_full_name && (
                                <p className="mt-1.5 text-xs text-rose-400">
                                    {errors.admin_full_name.message}
                                </p>
                            )}
                        </div>

                        {/* Email */}
                        <div>
                            <label
                                htmlFor="admin_email"
                                className="block text-xs font-semibold uppercase tracking-wider text-slate-400 mb-1.5"
                            >
                                Email Address
                            </label>
                            <div className="relative">
                                <Mail className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
                                <Input
                                    id="admin_email"
                                    type="email"
                                    placeholder="you@company.com"
                                    className="pl-10"
                                    {...register("admin_email")}
                                    disabled={isSubmitting}
                                />
                            </div>
                            {errors.admin_email && (
                                <p className="mt-1.5 text-xs text-rose-400">
                                    {errors.admin_email.message}
                                </p>
                            )}
                        </div>

                        {/* Password */}
                        <div>
                            <label
                                htmlFor="admin_password"
                                className="block text-xs font-semibold uppercase tracking-wider text-slate-400 mb-1.5"
                            >
                                Password
                            </label>
                            <div className="relative">
                                <Lock className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
                                <Input
                                    id="admin_password"
                                    type="password"
                                    placeholder="••••••••"
                                    className="pl-10"
                                    {...register("admin_password")}
                                    disabled={isSubmitting}
                                />
                            </div>
                            {errors.admin_password && (
                                <p className="mt-1.5 text-xs text-rose-400">
                                    {errors.admin_password.message}
                                </p>
                            )}
                            <p className="mt-1.5 text-[11px] text-slate-600">
                                Min 8 chars · uppercase · lowercase · digit · special character
                            </p>
                        </div>

                        {/* Submit */}
                        <button
                            type="submit"
                            disabled={isSubmitting}
                            className="group mt-2 flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-indigo-500 to-violet-600 px-5 py-3 text-sm font-semibold text-white shadow-lg shadow-indigo-500/25 transition-all duration-200 hover:shadow-indigo-500/40 hover:from-indigo-400 hover:to-violet-500 active:scale-[0.98] disabled:opacity-50 disabled:cursor-not-allowed"
                        >
                            {isSubmitting ? (
                                <>
                                    <svg
                                        className="h-4 w-4 animate-spin"
                                        fill="none"
                                        viewBox="0 0 24 24"
                                    >
                                        <circle
                                            className="opacity-25"
                                            cx="12"
                                            cy="12"
                                            r="10"
                                            stroke="currentColor"
                                            strokeWidth="4"
                                        />
                                        <path
                                            className="opacity-75"
                                            fill="currentColor"
                                            d="M4 12a8 8 0 018-8v8z"
                                        />
                                    </svg>
                                    Creating account…
                                </>
                            ) : (
                                <>
                                    Create Account
                                    <ArrowRight className="h-4 w-4 transition-transform duration-200 group-hover:translate-x-0.5" />
                                </>
                            )}
                        </button>
                    </form>

                    {/* Sign in link */}
                    <div className="mt-6 text-center">
                        <p className="text-sm text-slate-500">
                            Already have an account?{" "}
                            <Link
                                to="/login"
                                className="font-medium text-indigo-400 hover:text-indigo-300 transition-colors"
                            >
                                Sign in
                            </Link>
                        </p>
                    </div>
                </div>

                <p className="mt-6 text-center text-xs text-slate-600">
                    © 2026 GridStock · Multi-Tenant Inventory Platform
                </p>
            </div>
        </div>
    );
}
