import { equippedCosmetic } from '../game/cosmetics';

/** One of YOLDAŞ's faces (public/ui/yoldas/), in what the player has her wear (tools/yoldas_looks/bake.py). */
export function yoldasPic(file: string, look: string | null = equippedCosmetic('face')?.id ?? null): string {
  return `ui/yoldas/${look ? `${look.replace('look_', '')}/${file.replace(/\.\w+$/, '.webp')}` : file}`;
}
