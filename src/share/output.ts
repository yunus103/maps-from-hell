// Hands a file to the OS share sheet where files can be shared (phones), else downloads it.
export async function deliver(blob: Blob, filename: string, text?: string): Promise<'shared' | 'saved' | 'cancelled'> {
  const file = new File([blob], filename, { type: blob.type });
  if (navigator.canShare?.({ files: [file] })) {
    try {
      await navigator.share({ files: [file], text });
      return 'shared';
    } catch (e) {
      // AbortError: the player closed the sheet. Anything else: fall through to a download.
      if ((e as DOMException).name === 'AbortError') return 'cancelled';
    }
  }
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
  if (text) {
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      // Clipboard blocked (no focus / permission): the image download still happened.
    }
  }
  return 'saved';
}
