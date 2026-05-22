import { createFileRoute, redirect } from '@tanstack/react-router';
import { DashboardPage } from '@/pages/dashboard';
import { AppLayout } from '@/components/layout/app-layout';
import { authApi } from '@/api/auth';

export const Route = createFileRoute('/dashboard')({
  beforeLoad: () => {
    // Require authentication
    if (!authApi.isAuthenticated()) {
      throw redirect({ to: '/login' });
    }
  },
  component: () => (
    <AppLayout>
      <DashboardPage />
    </AppLayout>
  ),
});
