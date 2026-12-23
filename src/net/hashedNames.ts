// The copies a build puts under assets/ (vite.config.ts writes them, net/files.ts asks for them): content hash in the
// name, and models gzipped in parts, as no host unpacks them or goes on with a dropped download by itself.
// parts: 0 = the file as it is.
export type Copy = [hash: string, parts: number];

export function hashedNames(file: string, [hash, parts]: Copy): string[] {
  const name = `assets/${file.replace(/\.\w+$/, `.${hash}$&`)}`;
  if (parts < 2) return [parts ? `${name}.z` : name];
  return Array.from({ length: parts }, (_, i) => `${name}.${i}.z`);
}
