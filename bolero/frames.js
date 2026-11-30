async function decode(blob) {
  if (typeof createImageBitmap === 'function') {
    try { return await createImageBitmap(blob); } catch { /* Try the image decoder. */ }
  }
  const url = URL.createObjectURL(blob);
  try {
    const img = new Image();
    img.src = url;
    await img.decode();
    return img;
  } finally {
    URL.revokeObjectURL(url);
  }
}

export class FrameBank {
  constructor(manifest, height, onChange) {
    this.manifest = manifest;
    this.height = height;
    this.onChange = onChange;
    this.entries = new Map();
    this.wanted = [];
    this.active = 0;
  }

  paths(key) {
    const [subject, style, variant] = key.split('/').map(Number);
    const plates = this.manifest.subjects[subject];
    const primary = key === 'final' ? this.manifest.final : plates.frames[style];
    const alternate = plates?.variants?.[style]?.[variant - 1];
    const editions = alternate ? [alternate, primary] : [primary];
    const paths = editions.flatMap(edition => [edition[this.height].path, edition[720].path]);
    return [...new Set(paths)].map(path => path + '?v=' + this.manifest.version);
  }

  select(keys, decodedCount) {
    this.wanted = [...new Set(keys)];
    for (const [key, entry] of this.entries) {
      if (!this.wanted.includes(key)) {
        entry.controller.abort();
        entry.bitmap?.close?.();
        this.entries.delete(key);
      }
    }
    for (const [i, key] of this.wanted.entries()) {
      if (!this.entries.has(key)) {
        this.entries.set(key, {key, controller: new AbortController(), retry: 0, attempts: 0});
      }
      this.entries.get(key).decode = i < decodedCount;
    }
    this.pump();
  }

  get(key) { return this.entries.get(key)?.bitmap; }
  failed(key) { return this.entries.get(key)?.retry > Date.now(); }

  pump() {
    for (const key of this.wanted) {
      if (this.active >= 2) break;
      const entry = this.entries.get(key);
      if (entry.busy || entry.bitmap || (entry.blob && !entry.decode) || entry.retry > Date.now()) continue;
      entry.busy = true;
      this.active++;
      this.load(entry).catch(error => {
        if (entry.controller.signal.aborted) return;
        entry.retry = Date.now() + Math.min(15000, 900 * 2 ** entry.attempts++);
        console.warn('Frame unavailable', entry.key, error);
      }).finally(() => {
        this.active--;
        entry.busy = false;
        this.onChange();
        this.pump();
      });
    }
  }

  async load(entry) {
    const {signal} = entry.controller;
    let lastError;
    for (const path of this.paths(entry.key)) {
      try {
        if (!entry.blob || entry.path !== path) {
          const response = await fetch(path, {signal});
          if (!response.ok) throw new Error('HTTP ' + response.status);
          entry.blob = await response.blob();
          entry.path = path;
        }
        if (entry.decode && !signal.aborted) {
          const bitmap = await decode(entry.blob);
          if (signal.aborted) bitmap.close?.();
          else entry.bitmap = bitmap;
          entry.blob = null;
        }
        return;
      } catch (error) {
        if (signal.aborted) return;
        entry.blob = null;
        lastError = error;
      }
    }
    throw lastError;
  }
}
