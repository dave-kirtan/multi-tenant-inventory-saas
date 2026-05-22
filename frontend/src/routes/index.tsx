import { createFileRoute, redirect } from '@tanstack/react-router';

export const Route = createFileRoute('/')({
  beforeLoad: () => {
    // Root route redirects to dashboard or login
    throw redirect({ to: '/dashboard' });
  },
});
