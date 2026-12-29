import type { L10n } from '../game/types';

// Strings of the big pause map. The older map strings (title, legend) stay in strings.ts as S.map_*.
export const PM = {
  open_hint: { en: 'Open map', tr: 'Haritayı aç' },
  close: { en: 'Close', tr: 'Kapat' },
  find_me: { en: 'Find me', tr: 'Beni bul' },
  zoom_in: { en: 'Zoom in', tr: 'Yakınlaştır' },
  zoom_out: { en: 'Zoom out', tr: 'Uzaklaştır' },
  spots: { en: 'Spots found: {n}/{total}', tr: 'Keşfedilen yer: {n}/{total}' },
  unknown_name: { en: '???', tr: '???' },
  unknown_line: { en: "You've never been past here.", tr: 'Buradan hiç geçmedin.' },
  legend: { en: 'Legend', tr: 'Lejant' },
  leg_unknown: { en: 'Unknown spot', tr: 'Bilinmeyen yer' },
  leg_mechanic: { en: 'Mechanic', tr: 'Tamirci' },
  leg_garage: { en: 'Garage', tr: 'Garaj' },
  leg_dealer: { en: 'Dealer', tr: 'Galeri' },
  // For the HUD toast main.ts shows on discovery.
  new_spot: { en: 'New spot: {name}', tr: 'Yeni yer: {name}' },
  paid_spot: { en: '{name} +₺{n}', tr: '{name} +₺{n}' },
} satisfies Record<string, L10n>;

// One line per landmark id (MapData.landmarks[].id). An id without a line gets a card with its name only.
export const LANDMARK_LINES: Record<string, L10n> = {
  barbaros: {
    tr: 'Barbaros denizleri fethetti, sen bu kavşaktan sağ çık yeter.',
    en: 'Barbaros conquered the seas. You just get out of this junction alive.',
  },
  iskele: { tr: 'Vapur kaçar, simit kaçmaz. Martıya güvenme.', en: "Ferries leave, the simit stays. Don't trust the gulls." },
  kartal: { tr: 'Maç günü buraya park eden, arabasını bir daha görmez.', en: 'Park here on match day and say goodbye to your car.' },
  mosque: { tr: 'Önünden korna çalarak geçme, ayıp olur abi.', en: "Don't honk your way past, abi. Have some manners." },
  saat_kulesi: { tr: 'Saat doğru gösteriyor. Geç kalan sensin.', en: "The clock is right. You're the one who's late." },
  stadium: {
    tr: 'Maç çıkışı buradan geçen ya sabreder ya marş söyler.',
    en: 'After a match you either wait it out or join the chant.',
  },
  galata_kulesi: {
    tr: 'Herkes tepesine çıkmak ister, kurye etrafında döner durur.',
    en: 'Everyone wants to climb it. Couriers just circle it.',
  },
};

// Under the toast of the first pass, read at speed: short. By landmark id.
export const LANDMARK_QUIPS: Record<string, L10n> = {
  barbaros: { tr: 'Denizleri aştı, bu kavşağı aşamadı.', en: 'Crossed every sea, stuck at this junction.' },
  galata_koprusu: { tr: 'Bin olta, üç istavrit.', en: 'A thousand rods, three fish.' },
  galata_kulesi: { tr: 'Hezarfen buradan uçtu, sen dürüm taşıyorsun.', en: 'A man flew off this. You carry kebab.' },
  galataport: { tr: 'Bir kahvesi senin yevmiyen.', en: "One coffee here is your day's pay." },
  iskele: { tr: 'Koşma, o vapur çoktan kalktı.', en: "Don't run, that ferry's gone." },
  kabatas_iskele: { tr: 'Millet Adalar’a, sen üçüncü kata.', en: 'They sail to the islands, you climb to the third floor.' },
  kamondo: { tr: 'Dolana dolana çıkıyor, aynı YOLDAŞ.', en: 'Never goes straight. Reminds you of someone?' },
  karakoy_iskele: { tr: 'Balık ekmek kokuyor. Sakın durma.', en: 'Smells of fish sandwich. Do not stop.' },
  kartal: { tr: 'Herkes burada buluşur, kimse kimseyi bulamaz.', en: 'Everyone meets here, nobody finds anybody.' },
  kilic_ali_pasa: { tr: 'Mimar Sinan yaptı. Navigasyonsuz.', en: 'Built by Sinan. Without navigation.' },
  mosque: { tr: 'Manzara bedava, park yeri yok.', en: 'The view is free. Parking is a myth.' },
  nusretiye: { tr: 'Yüz kere geçtin, adını yeni öğrendin.', en: 'Passed it a hundred times, just learned its name.' },
  saat_kulesi: { tr: 'Saat çalışıyor. Sen de çalış.', en: 'The clock is working. So should you.' },
  stadium: { tr: 'Maç günü bu yolu unut.', en: 'On match day, forget this road.' },
  tophane_cesmesi: { tr: 'Üç yüz yıllık, hâlâ senin arabadan temiz.', en: 'Three hundred years old, still cleaner than your car.' },
  yuksek_kaldirim: { tr: 'Merdiven o. YOLDAŞ dese de girme.', en: 'Those are stairs. Whatever YOLDAŞ says.' },
};
