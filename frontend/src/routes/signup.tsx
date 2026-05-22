import { createFileRoute, redirect } from "@tanstack/react-router";
import { SignupPage } from "@/pages/signup";
import { authApi } from "@/api/auth";

export const Route = createFileRoute("/signup")({
  beforeLoad: () => {
    // Redirect to dashboard if already authenticated
    if (authApi.isAuthenticated()) {
      throw redirect({ to: "/dashboard" });
    }
  },
  component: SignupPage,
});
