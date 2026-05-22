import { createFileRoute, redirect } from "@tanstack/react-router";
import { InventoryPage } from "@/pages/inventory";
import { AppLayout } from "@/components/layout/app-layout";
import { authApi } from "@/api/auth";

export const Route = createFileRoute("/inventory")({
  beforeLoad: () => {
    if (!authApi.isAuthenticated()) {
      throw redirect({ to: "/login" });
    }
  },
  component: () => (
    <AppLayout>
      <InventoryPage />
    </AppLayout>
  ),
});
