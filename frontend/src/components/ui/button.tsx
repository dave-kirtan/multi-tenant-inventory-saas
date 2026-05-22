import * as React from 'react';
import { cn } from '@/lib/utils';

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'default' | 'destructive' | 'outline' | 'ghost' | 'subtle';
  size?: 'default' | 'sm' | 'lg' | 'icon';
}

const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant = 'default', size = 'default', ...props }, ref) => {
    return (
      <button
        className={cn(
          'inline-flex items-center justify-center font-medium transition-all duration-200',
          'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 focus-visible:ring-offset-2 focus-visible:ring-offset-transparent',
          'disabled:pointer-events-none disabled:opacity-40',
          'rounded-xl select-none',
          {
            // Default — indigo gradient with glow
            'bg-gradient-to-r from-indigo-500 to-violet-600 text-white shadow-lg shadow-indigo-500/25 hover:shadow-indigo-500/40 hover:from-indigo-400 hover:to-violet-500 active:scale-[0.98]':
              variant === 'default',
            // Destructive
            'bg-gradient-to-r from-rose-500 to-red-600 text-white shadow-lg shadow-rose-500/25 hover:shadow-rose-500/40 hover:from-rose-400 hover:to-red-500 active:scale-[0.98]':
              variant === 'destructive',
            // Outline
            'border border-white/10 bg-white/5 text-slate-200 hover:bg-white/10 hover:border-white/20 backdrop-blur-sm':
              variant === 'outline',
            // Ghost
            'text-slate-300 hover:bg-white/8 hover:text-white':
              variant === 'ghost',
            // Subtle — for secondary actions
            'bg-indigo-500/10 text-indigo-300 hover:bg-indigo-500/20 hover:text-indigo-200':
              variant === 'subtle',
          },
          {
            'h-10 px-5 py-2 text-sm': size === 'default',
            'h-8 px-3 py-1 text-xs': size === 'sm',
            'h-12 px-7 py-3 text-base': size === 'lg',
            'h-9 w-9 p-0': size === 'icon',
          },
          className
        )}
        ref={ref}
        {...props}
      />
    );
  }
);
Button.displayName = 'Button';

export { Button };
