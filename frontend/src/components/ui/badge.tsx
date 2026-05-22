import * as React from 'react';
import { cn } from '@/lib/utils';

export interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  variant?: 'default' | 'success' | 'warning' | 'destructive' | 'outline' | 'info';
}

function Badge({ className, variant = 'default', ...props }: BadgeProps) {
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium',
        'transition-colors duration-200',
        {
          'bg-indigo-500/15 text-indigo-300 ring-1 ring-indigo-500/25': variant === 'default',
          'bg-emerald-500/15 text-emerald-300 ring-1 ring-emerald-500/25': variant === 'success',
          'bg-amber-500/15 text-amber-300 ring-1 ring-amber-500/25': variant === 'warning',
          'bg-rose-500/15 text-rose-300 ring-1 ring-rose-500/25': variant === 'destructive',
          'bg-sky-500/15 text-sky-300 ring-1 ring-sky-500/25': variant === 'info',
          'bg-white/5 text-slate-300 ring-1 ring-white/15': variant === 'outline',
        },
        className
      )}
      {...props}
    />
  );
}

export { Badge };
