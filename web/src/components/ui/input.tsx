// shadcn/ui Input (https://ui.shadcn.com/docs/components/input)
import * as React from 'react';
import { cn } from '@/lib/utils';

export function Input({ className, type, ...props }: React.ComponentProps<'input'>) {
  return (
    <input type={type} data-slot="input"
      className={cn('flex h-10 w-full min-w-0 rounded-xl border border-input bg-card px-3 py-1 text-sm text-foreground shadow-none outline-none placeholder:text-muted-foreground focus-visible:ring-[3px] focus-visible:ring-ring/30 disabled:opacity-50', className)}
      {...props} />
  );
}
