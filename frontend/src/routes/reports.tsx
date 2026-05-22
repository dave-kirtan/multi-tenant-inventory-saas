import { createFileRoute, redirect } from '@tanstack/react-router';
import { ReportsPage } from '@/pages/reports';
import { AppLayout } from '@/components/layout/app-layout';
import { authApi } from '@/api/auth';

export const Route = createFileRoute('/reports')({
  beforeLoad: () => {
    if (!authApi.isAuthenticated()) {
      throw redirect({ to: '/login' });
    }
  },
  component: () => (
    <AppLayout>
      <ReportsPage />
    </AppLayout>
  ),
});
