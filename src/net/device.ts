export type DeviceClass = 'mobile' | 'tablet' | 'desktop';

// Coarse device class for feedback and analytics: a touch-first screen whose short side is at least 600 CSS px
// counts as a tablet.
export function deviceClass(): DeviceClass {
  if (!matchMedia('(pointer: coarse)').matches) return 'desktop';
  return Math.min(screen.width, screen.height) >= 600 ? 'tablet' : 'mobile';
}

// The app whose built-in browser this is: where the links in our social posts open.
type Names = [RegExp, string][];
const named = (list: Names): string | undefined => list.find(([re]) => re.test(navigator.userAgent))?.[1];
const APPS: Names = [
  [/instagram/i, 'instagram'], [/Barcelona/, 'threads'], [/tiktok|musical_ly|bytedance/i, 'tiktok'], [/FBAN|FBAV/, 'facebook'], [/Snapchat/, 'snapchat'],
  [/Twitter/, 'x'],
];
export const hostApp = (): string | undefined => named(APPS);

const SYSTEMS: Names = [[/iPhone|iPad|iPod/, 'ios'], [/Android/, 'android'], [/Windows/, 'windows'], [/CrOS/, 'chromeos'], [/Macintosh/, 'mac'], [/Linux/, 'linux']];
/** An iPad calls itself a Mac; no Mac has a touch screen. */
export const systemName = (): string => {
  const name = named(SYSTEMS) ?? 'other';
  return name === 'mac' && navigator.maxTouchPoints > 1 ? 'ios' : name;
};
// The others all claim to be Chrome or Safari as well, so those come last.
const BROWSERS: Names = [
  [/SamsungBrowser/, 'samsung'], [/Edg/, 'edge'], [/OPR\/|OPT\//, 'opera'], [/YaBrowser/, 'yandex'], [/MiuiBrowser/, 'miui'], [/HuaweiBrowser/, 'huawei'],
  [/Firefox|FxiOS/, 'firefox'], [/Chrome|CriOS/, 'chrome'], [/Safari/, 'safari'],
];
export const browserName = (): string => named(BROWSERS) ?? 'other';
