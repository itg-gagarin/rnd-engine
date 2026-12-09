// Upload and download in pieces (the server accepts and returns about 4.5 MB per request; ARCHITECTURE section 4).
import { api, ApiError } from './api';

async function sha256(buf: ArrayBuffer): Promise<string> {
  const d = await crypto.subtle.digest('SHA-256', buf);
  return [...new Uint8Array(d)].map((b) => b.toString(16).padStart(2, '0')).join('');
}

export async function uploadFile(productId: number, kind: string, file: File, onProgress: (share: number) => void) {
  const buf = await file.arrayBuffer();
  const { file: f } = await api<{ file: { id: number; part_size: number; part_count: number } }>(`/products/${productId}/files`, {
    method: 'POST', body: { kind, file_name: file.name, size_bytes: file.size, sha256: await sha256(buf), content_type: file.type },
  });
  for (let i = 0; i < f.part_count; i++) {
    const piece = buf.slice(i * f.part_size, (i + 1) * f.part_size);
    let res: Response | null = null;
    for (let attempt = 0; attempt < 3 && !res?.ok; attempt++) {      // retry a piece up to 3 times on a network blip
      res = await fetch(`/api/files/${f.id}/parts/${i}`, { method: 'PUT', body: piece, headers: { 'content-type': 'application/octet-stream' } }).catch(() => null);
      if (res && !res.ok && res.status < 500) break;
    }
    if (!res?.ok) {
      const msg = res ? (await res.json().catch(() => ({}))).error : null;
      throw new ApiError(res?.status ?? 0, msg || `Piece ${i + 1} of ${f.part_count} could not be sent. Try again.`);
    }
    onProgress((i + 1) / f.part_count);
  }
  return api<{ file: { id: number } }>(`/files/${f.id}/complete`, { method: 'POST' });
}

export interface StoredFile { id: number; file_name: string; part_count: number; content_type: string }

/** Fetch every piece of a stored file and join them into one Blob. */
export async function fetchBlob(file: StoredFile): Promise<Blob> {
  const parts: ArrayBuffer[] = [];
  for (let i = 0; i < file.part_count; i++) {
    const res = await fetch(`/api/files/${file.id}/parts/${i}`);
    if (!res.ok) throw new ApiError(res.status, (await res.json().catch(() => ({}))).error || 'The download failed.');
    parts.push(await res.arrayBuffer());
  }
  return new Blob(parts, { type: file.content_type || 'application/octet-stream' });
}

export async function downloadFile(file: StoredFile) {
  const url = URL.createObjectURL(await fetchBlob(file));
  const a = Object.assign(document.createElement('a'), { href: url, download: file.file_name.split('/').pop() });
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}

export const size = (n: number) => (n >= 1048576 ? `${(n / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1024))} KB`);
