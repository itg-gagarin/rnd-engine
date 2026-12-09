// shadcn/ui Badge (https://ui.shadcn.com/docs/components/badge) with status variants.
import * as React from 'react';
import { cva, type VariantProps } from 'class-variance-authority';
import { cn } from '@/lib/utils';

const badgeVariants = cva('inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-medium whitespace-nowrap', {
  variants: {
    variant: {
      default: 'border-transparent bg-accent text-accent-foreground',
      secondary: 'border-transparent bg-secondary text-muted-foreground',
      success: 'border-transparent bg-[#e3efe6] text-[#2f6b45]',
      warning: 'border-transparent bg-[#f7ecd6] text-[#94650f]',
      danger: 'border-transparent bg-[#f8e1dd] text-[#a8392d]',
      info: 'border-transparent bg-[#e2e9f4] text-[#3f659c]',
      outline: 'border-border text-foreground',
    },
  },
  defaultVariants: { variant: 'default' },
});

export function Badge({ className, variant, ...props }: React.ComponentProps<'span'> & VariantProps<typeof badgeVariants>) {
  return <span data-slot="badge" className={cn(badgeVariants({ variant }), className)} {...props} />;
}
