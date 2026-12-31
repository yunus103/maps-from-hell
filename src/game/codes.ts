// The code box in the settings (ui/codesRow.ts): what a code does and what it answers. The codes are given out in private
// and this repository is public, so only their hashes are in here. Plain TS.
import { saveSettings, settings } from '../settings';
import { BUILDS } from './builds';
import { bank, equip, giveParts, giveVehicles, grantCosmetic, grantVehicle } from './economy';
import { liftRank } from './progression';
import { buildState } from './rewards';
import { hasRun } from './runSave';
import { codeEntered } from './telemetry';
import type { L10n } from './types';
import { setUnlocked, unlocked, type Unlock } from './unlocks';
import { VEHICLES } from './vehicles';

const SALT = 'mfh.codes:';
const ROUNDS = 600_000;
const MONEY = 10000; // ₺
const RAM = 'front_kocbasi';

const t = (tr: string, en: string): L10n => ({ tr, en });
const into = ({ tr, en }: L10n, rank: L10n): L10n => t(tr.replace('{rank}', rank.tr), en.replace('{rank}', rank.en));

function toggle(id: Unlock, on: L10n, off: L10n): L10n {
  setUnlocked(id, !unlocked(id));
  return unlocked(id) ? on : off;
}

interface Code { id: string; hash: string; run(): L10n } // run: does it and says so
const CODES: Code[] = [
  {
    id: 'uncensored', hash: '74699cc913fd0ee209d991ddfc3edbeb2a6271cfcfd6a401a9d74bd373418d90',
    run() {
      setUnlocked('uncensored', true);
      settings.swearFilter = false;
      saveSettings();
      return t('Artık ağzına geleni söyler, sonra bana kızma. 18+, yanında çocuk varsa dinletme.', 'She says whatever she likes now, so no complaints. 18+, not around kids.');
    },
  },
  {
    id: 'money', hash: 'e6ee5cab1cee1e0e87005235b4b7b98e263e91e325f7a82cadf72ba16cae5de1',
    run() {
      bank(MONEY);
      return t('₺10.000 yattı. Kimden geldi diye sorma.', "₺10,000 just landed. Don't ask who from.");
    },
  },
  {
    id: 'vehicles', hash: 'f9303bd85dd3e7110081d211cd5265cd74d3fa922d73205cf94a5db1b4be0544',
    run() {
      giveVehicles(Object.values(VEHICLES).filter((v) => !v.won).map((v) => v.id));
      for (const { vehicle } of BUILDS) grantVehicle(vehicle, buildState(vehicle)!.color);
      return t('Bütün araçlar garajda. Anahtarları karıştırma.', "Every vehicle is in your garage. Don't mix up the keys.");
    },
  },
  {
    id: 'parts', hash: '8ff11167832ab103eb70343d850c467a8bb4e971872d9dd46df7bf5949392845',
    run() {
      giveParts();
      grantCosmetic(RAM);
      equip('front', RAM);
      return t('Motor, lastik, kaporta hepsi ful. Koçbaşı da ustanın hediyesi.', 'Engine, tyres, body: all maxed out. The battering ram is on the house.');
    },
  },
  {
    id: 'rank', hash: '5787aba05be8f3ed06e559f6b8b206eacd9f9fc6da957c0a1cb831fdfe9ec14d',
    run() {
      const lift = liftRank(hasRun('career'));
      if (!lift) return t('Daha yukarısı yok, zaten en tepedesin.', "There's nothing above you. You're at the top.");
      const { rank, later } = lift;
      return into(later
        ? t('Tamam, konuşuldu. Yarım mesaini bitirince {rank} oluyorsun.', 'Done, they had a word. Finish the shift you are on and you become {rank}.')
        : t('Dayın bi telefon açtı. Yeni rütben: {rank}.', 'Your uncle made a call. Your new rank: {rank}.'), rank.name);
    },
  },
  {
    id: 'tank', hash: '7feee8591f3a8d6ae35a828d6650c7d6bd445cdaef40feb78dc9eea21d3258ae',
    run: () => toggle('tank',
      t('Açık. Vur geç, araba da yük de çizilmez. Günün Rotası hariç.', 'On. Hit whatever you like, nothing marks the car or the load. Not in the Daily Route.'),
      t('Kapalı. Çarparsan yine cebinden çıkar.', 'Off. What you hit, you pay for again.')),
  },
  {
    id: 'liar', hash: '68f58fecaba968105b3ef591103aa09234c5f7157fe78d33ef38b95f04113d1f',
    run: () => toggle('liar',
      t('Açık. YOLDAŞ bulduğu her fırsatta yalan söyler. Günün Rotası hariç.', 'On. YOLDAŞ lies every chance she gets. Not in the Daily Route.'),
      t('Kapalı. Yine yalan söyler de her seferinde değil.', 'Off. She still lies, just not every single time.')),
  },
];

const WRONG: L10n[] = [
  t('Kod yanlış. Bunu sana YOLDAŞ mı verdi?', 'Wrong code. Did YOLDAŞ give you that?'),
  t('Öyle bir kod yok. Kafandan mı uydurdun?', 'No such code. Did you make that up?'),
  t('Bu ne lan, klavyeye kedi mi bastı?', 'What is this, did a cat walk over the keys?'),
];
let wrong = 0;

// Any way of typing it: "kod", "KOD", "k o d", with or without the Turkish letters.
const normal = (typed: string): string => typed.toLocaleUpperCase('tr').normalize('NFD').replace(/[^A-Z0-9]/g, '');

// Slow on purpose (a fraction of a second): the hashes are public, and a word list runs through a fast hash in no time.
async function hashOf(code: string): Promise<string> {
  const text = new TextEncoder();
  const key = await crypto.subtle.importKey('raw', text.encode(code), 'PBKDF2', false, ['deriveBits']);
  const bits = await crypto.subtle.deriveBits({ name: 'PBKDF2', hash: 'SHA-256', salt: text.encode(SALT), iterations: ROUNDS }, key, 256);
  return Array.from(new Uint8Array(bits), (b) => b.toString(16).padStart(2, '0')).join('');
}

/** Tries a code: does what it is for, and returns the line to show. */
export async function enterCode(typed: string): Promise<{ ok: boolean; line: L10n }> {
  const hash = await hashOf(normal(typed));
  const code = CODES.find((c) => c.hash === hash);
  codeEntered(code?.id ?? null, !!code && code.id !== 'uncensored');
  return code ? { ok: true, line: code.run() } : { ok: false, line: WRONG[wrong++ % WRONG.length] };
}
