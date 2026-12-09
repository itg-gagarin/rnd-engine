// shadcn/ui Table (https://ui.shadcn.com/docs/components/table); plain inside a Card (no outer border of its own).
import * as React from 'react';
import { cn } from '@/lib/utils';

export function Table({ className, ...props }: React.ComponentProps<'table'>) {
  return <div className="relative w-full overflow-x-auto"><table data-slot="table" className={cn('w-full caption-bottom text-sm !border-0 !rounded-none !bg-transparent', className)} {...props} /></div>;
}
export function TableHeader({ className, ...props }: React.ComponentProps<'thead'>) {
  return <thead data-slot="table-header" className={cn('[&_tr]:border-b', className)} {...props} />;
}
export function TableBody({ className, ...props }: React.ComponentProps<'tbody'>) {
  return <tbody data-slot="table-body" className={cn('[&_tr:last-child_td]:!border-0', className)} {...props} />;
}
export function TableRow({ className, ...props }: React.ComponentProps<'tr'>) {
  return <tr data-slot="table-row" className={cn('transition-colors hover:bg-secondary/60', className)} {...props} />;
}
export function TableHead({ className, ...props }: React.ComponentProps<'th'>) {
  return <th data-slot="table-head" className={cn('!bg-transparent !px-3 !py-2.5 text-left align-middle !font-sans !text-xs !font-medium !normal-case !tracking-normal !text-muted-foreground', className)} {...props} />;
}
export function TableCell({ className, ...props }: React.ComponentProps<'td'>) {
  return <td data-slot="table-cell" className={cn('!px-3 !py-3 align-middle', className)} {...props} />;
}
