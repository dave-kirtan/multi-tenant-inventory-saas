import { createFileRoute, redirect } from '@tanstack/react-router';
import { LoginPage } from '@/pages/login';
import { authApi } from '@/api/auth';

export const Route = createFileRoute('/login')({
  beforeLoad: () => {
    // Redirect to dashboard if already authenticated
    if (authApi.isAuthenticated()) {
      throw redirect({ to: '/dashboard' });
    }
  },
  component: LoginPage,
});
