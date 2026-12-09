// A Card whose header opens and closes its content (owner's request 9 Dec 2026: long pages fold by section).
import * as React from 'react';
import { ChevronDown } from 'lucide-react';
import { Card } from '@/components/ui/card';
import { cn } from '@/lib/utils';

export function CollapsibleCard({ title, description, meta, defaultOpen = true, className, children }:
  { title: React.ReactNode; description?: React.ReactNode; meta?: React.ReactNode; defaultOpen?: boolean; className?: string; children: React.ReactNode }) {
  const [open, setOpen] = React.useState(defaultOpen);
  return (
    <Card className={cn('overflow-hidden', className)}>
      <button type="button" data-shell onClick={() => setOpen(!open)} aria-expanded={open}
        className="!m-0 flex w-full items-center gap-3 !rounded-none !bg-transparent !px-5 !py-4 text-left !text-foreground hover:!bg-secondary/50">
        <span className="min-w-0 flex-1">
          <span className="block text-[15px] font-semibold tracking-tight">{title}</span>
          {description && <span className="mt-0.5 block text-sm font-normal text-muted-foreground">{description}</span>}
        </span>
        {meta && <span className="shrink-0 text-sm font-normal text-muted-foreground">{meta}</span>}
        <ChevronDown className={cn('size-4 shrink-0 text-muted-foreground transition-transform', open && 'rotate-180')} />
      </button>
      {open && <div className="px-5 pb-5">{children}</div>}
    </Card>
  );
}
