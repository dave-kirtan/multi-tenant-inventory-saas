import { createFileRoute, redirect } from "@tanstack/react-router";
import { ProductsPage } from "@/pages/products";
import { AppLayout } from "@/components/layout/app-layout";
import { authApi } from "@/api/auth";

export const Route = createFileRoute("/products")({
  beforeLoad: () => {
    if (!authApi.isAuthenticated()) {
      throw redirect({ to: "/login" });
    }
  },
  component: () => (
    <AppLayout>
      <ProductsPage />
    </AppLayout>
  ),
});
