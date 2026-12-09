// shadcn/ui Checkbox (https://ui.shadcn.com/docs/components/checkbox)
import * as React from 'react';
import * as CheckboxPrimitive from '@radix-ui/react-checkbox';
import { CheckIcon } from 'lucide-react';
import { cn } from '@/lib/utils';

export function Checkbox({ className, ...props }: React.ComponentProps<typeof CheckboxPrimitive.Root>) {
  return (
    <CheckboxPrimitive.Root data-slot="checkbox"
      className={cn('peer size-[18px] shrink-0 rounded-[6px] border border-input bg-card p-0 text-white outline-none focus-visible:ring-[3px] focus-visible:ring-ring/40 data-[state=checked]:border-primary data-[state=checked]:bg-primary disabled:opacity-50', className)}
      {...props}>
      <CheckboxPrimitive.Indicator className="flex items-center justify-center text-current"><CheckIcon className="size-3.5" /></CheckboxPrimitive.Indicator>
    </CheckboxPrimitive.Root>
  );
}
