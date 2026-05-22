import { createFileRoute, redirect } from '@tanstack/react-router';
import { SuppliersPage } from '@/pages/suppliers';
import { AppLayout } from '@/components/layout/app-layout';
import { authApi } from '@/api/auth';

export const Route = createFileRoute('/suppliers')({
  beforeLoad: () => {
    if (!authApi.isAuthenticated()) {
      throw redirect({ to: '/login' });
    }
  },
  component: () => (
    <AppLayout>
      <SuppliersPage />
    </AppLayout>
  ),
});
