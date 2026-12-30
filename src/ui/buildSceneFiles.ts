import type { BuildStep } from '../game/builds';
import { BUILD_DIR } from '../buildProps';
import { MOBILE } from '../quality';

export type SetId = 'yard' | 'shop';
export const setOf = (step: BuildStep): SetId => (step === 'shell' ? 'yard' : 'shop');
export const setUrl = (id: SetId) => `${BUILD_DIR}${MOBILE ? 'm/' : ''}${id}.glb`;
