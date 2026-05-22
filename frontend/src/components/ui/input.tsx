import * as React from 'react';
import { cn } from '@/lib/utils';

const Input = React.forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement>>(
  ({ className, type, ...props }, ref) => {
    return (
      <input
        type={type}
        className={cn(
          'flex h-10 w-full rounded-xl px-4 py-2',
          'bg-white/5 border border-white/10 text-white',
          'text-sm placeholder:text-slate-500',
          'transition-all duration-200',
          'focus:outline-none focus:ring-2 focus:ring-indigo-500/50 focus:border-indigo-500/60 focus:bg-white/8',
          'hover:border-white/20 hover:bg-white/7',
          'disabled:cursor-not-allowed disabled:opacity-40',
          className
        )}
        ref={ref}
        {...props}
      />
    );
  }
);
Input.displayName = 'Input';

export { Input };
