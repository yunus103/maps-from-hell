import type { MeshStandardMaterial, Texture } from 'three';

export const tailGlow = { value: 0 };

// Street cars pack a continuous paint mask into the albedo alpha channel. A single
// triangle can cross a panel seam, a rubber seal and the window behind it.
export function coatKey(map: Texture | null) {
  if (map?.name === 'coat_sedan' || map?.name === 'coat_hd') return 'mfh-coat-hd';
  return map?.name === 'coat_v4' ? 'mfh-coat-v4' : 'mfh-paint';
}

export function shadeCoat(shader: Parameters<MeshStandardMaterial['onBeforeCompile']>[0], map: Texture | null) {
  const key = coatKey(map);
  if (key === 'mfh-paint') return;
  const hd = key === 'mfh-coat-hd';
  shader.uniforms.tailGlow = tailGlow;
  shader.vertexShader = 'varying vec3 vPanelPosition;\n' + shader.vertexShader
    .replace('#include <begin_vertex>', '#include <begin_vertex>\nvPanelPosition = position;');
  shader.fragmentShader = 'varying vec3 vPanelPosition;\nuniform float tailGlow;\n' + shader.fragmentShader;
  shader.fragmentShader = shader.fragmentShader
    .replace('#include <map_fragment>', `
      vec4 panel = texture2D(map, vMapUv);
      float coat = clamp((panel.a - .125) / .875, 0., 1.);
      diffuseColor.rgb = panel.rgb * mix(vec3(1.), diffuseColor.rgb, coat);
      // Compress painted-in reflections on dark upper glazing. Use the original
      // untinted RGB so a black respray never turns the sheet metal into glass.
      float belt = smoothstep(.93, 1.14, vPanelPosition.y);
      float pane = belt * (1. - coat) * (1. - smoothstep(.16, .36, panel.g))
        * smoothstep(.001, .016, panel.g);
      ${hd ? '' : 'diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.018,.042,.063) + panel.rgb * .23, pane);'}
    `)
    .replace('#include <roughnessmap_fragment>', `
      float roughnessFactor = ${hd ? 'mix(.85, .62, coat)' : 'mix(mix(.54, .34, coat), .34, pane)'};
    `)
    .replace('#include <opaque_fragment>', `
      // Broad sky reflection tied to the actual hemisphere light. No extra cube
      // camera or environment lookup, and it dims naturally at night.
      #if NUM_HEMI_LIGHTS > 0
        vec3 eye = normalize(vViewPosition);
        float sky = dot(reflect(-eye, normal), hemisphereLights[0].direction);
        float grazing = 1. - saturate(dot(eye, normal));
        float sheen = .011 + .055 * grazing * grazing;
        outgoingLight += hemisphereLights[0].skyColor * smoothstep(-.15, .65, sky)
          * (sheen * mix(.58, 1., coat) + pane * .043) ${hd ? '* .28' : ''};
      #endif
      // Locate red lens texels behind the rear axle before the player's tint.
      float lens = smoothstep(.10, .38, panel.r - max(panel.g, panel.b) * 2.)
        * (1. - coat) * smoothstep(.66, .95, -vPanelPosition.z);
      outgoingLight += vec3(1., .035, .012) * lens * tailGlow;
      #include <opaque_fragment>
    `);
}
