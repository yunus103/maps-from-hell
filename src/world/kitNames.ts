// What a painted module (P_, tools/map/kit3) is, as the K_ kit names it: colliders, street-lamp light and the
// pedestrians go by those names. By prefix, first match wins.
const KIND: [string, string][] = [
  ['P_up', 'K_facade'], ['P_gr', 'K_ground'], ['P_sh', 'K_shop'], ['P_corner', 'K_corner'],
  ['P_prop_lamp', 'K_lamp_street'], ['P_prop_tree', 'K_tree'], ['P_prop_bollard', 'K_bollard'], ['P_prop_bench', 'K_bench'],
  ['P_prop_planter', 'K_planter'], ['P_prop_pot_a', 'K_pot_a'], ['P_prop_pot_b', 'K_pot_b'], ['P_prop_pot_c', 'K_pot_teneke_a'],
  ['P_prop_pot_d', 'K_pot_snake'], ['P_prop_pot_e', 'K_pot_lemon'], ['P_prop_pot_f', 'K_pot_fig'], ['P_prop_pot_g', 'K_pot_hanging'],
  ['P_deco_flowerbox', 'K_pot_box'], ['P_prop_bucket', 'K_bucket_flowers'], ['P_prop_bin', 'K_trash'], ['P_prop_elecbox', 'K_elecbox'],
  ['P_prop_scooter', 'K_scooter'], ['P_prop_crate_c', 'K_crate_stack'], ['P_prop_crate_d', 'K_crate_stand'], ['P_prop_crate', 'K_crate'],
  ['P_prop_stool', 'K_stool'], ['P_prop_teatable', 'K_tea_table'], ['P_prop_chairs', 'K_chairs_plastic'], ['P_prop_board', 'K_aframe'],
  ['P_prop_tup', 'K_tup_cart'], ['P_prop_simit', 'K_simit_cart'],
];

// Balconies of the kit's fronts: where a figure stands, x along the module and floor height (cutscenes that lower a
// basket). The K_ ones clear of their flower boxes; of the painted fronts the first-floor ones (uppers.py SPEC, B).
export const BALCONIES: Record<string, [number, number][]> = {
  K_balcony_w3_a: [[0.55, 0]], K_balcony_w3_b: [[0.8, 0]], K_balcony_w4_c: [[-0.5, 0]],
  P_up_w4_f2_b: [[2, 3.6]], P_up_w4_f4_b: [[2, 3.6]], P_up_w6_f2_c: [[3, 3.6]], P_up_w6_f2_d: [[4.35, 3.6]], P_up_w6_f3_e: [[4.3, 3.6]],
  P_up_w6_f4_e: [[1.78, 3.6]], P_up_w8_f3_e: [[4, 3.6]], P_up_w8_f4_e: [[1.7, 3.6], [6.3, 3.6]],
};

const kinds = new Map<string, string>(); // asked once per placement of the city
export function kitKind(name: string) {
  let kind = kinds.get(name);
  if (kind === undefined) {
    const k = name.startsWith('P_') && KIND.find(([p]) => name.startsWith(p));
    kinds.set(name, (kind = k ? k[1] + name.slice(k[0].length) : name));
  }
  return kind;
}
