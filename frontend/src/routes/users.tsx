import { createFileRoute, redirect } from '@tanstack/react-router';
import { UsersPage } from '@/pages/users';
import { AppLayout } from '@/components/layout/app-layout';
import { authApi } from '@/api/auth';

export const Route = createFileRoute('/users')({
  beforeLoad: () => {
    if (!authApi.isAuthenticated()) {
      throw redirect({ to: '/login' });
    }
  },
  component: () => (
    <AppLayout>
      <UsersPage />
    </AppLayout>
  ),
});
