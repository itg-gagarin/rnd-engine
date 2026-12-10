// A pop-up form on the browser's own <dialog> (Esc closes it, focus stays inside); no extra library.
import * as React from 'react';
import { X } from 'lucide-react';

export function Modal({ open, onClose, title, children }: { open: boolean; onClose: () => void; title: string; children: React.ReactNode }) {
  const ref = React.useRef<HTMLDialogElement>(null);
  React.useEffect(() => {
    const d = ref.current; if (!d) return;
    if (open && !d.open) d.showModal(); else if (!open && d.open) d.close();
  }, [open]);
  return (
    <dialog ref={ref} onClose={onClose} onClick={(e) => { if (e.target === ref.current) onClose(); }}
      className="m-auto w-[min(520px,calc(100vw-2rem))] rounded-2xl border border-border bg-card p-0 text-foreground shadow-xl backdrop:bg-black/30">
      <div className="flex items-center justify-between border-b border-border px-5 py-4">
        <b className="text-base">{title}</b>
        <button type="button" data-shell onClick={onClose} aria-label="Close" className="grid size-8 place-items-center rounded-lg !bg-transparent !p-0 text-muted-foreground hover:!bg-secondary"><X className="size-4" /></button>
      </div>
      <div className="grid gap-3 p-5">{children}</div>
    </dialog>
  );
}
