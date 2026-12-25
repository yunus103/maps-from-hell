export type DeviceClass = 'mobile' | 'tablet' | 'desktop';

// Coarse device class for feedback and analytics: a touch-first screen whose short side is at least 600 CSS px
// counts as a tablet.
export function deviceClass(): DeviceClass {
  if (!matchMedia('(pointer: coarse)').matches) return 'desktop';
  return Math.min(screen.width, screen.height) >= 600 ? 'tablet' : 'mobile';
}

// The app whose built-in browser this is: where the links in our social posts open.
const APPS: [RegExp, string][] = [[/instagram/i, 'instagram'], [/tiktok|musical_ly|bytedance/i, 'tiktok'], [/FBAN|FBAV/, 'facebook']];
export const hostApp = (): string | undefined => APPS.find(([re]) => re.test(navigator.userAgent))?.[1];
