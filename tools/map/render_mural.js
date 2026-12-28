// Runs in the game's page (tools/map/render_mural.py): renders each mural spot's two faces and returns them as raw
// sRGB pixels with the sky cut out, stored GAIN times darker than the street's linear light (traps.ts MURAL, GAIN).
(async () => {
  const H = 12, FACE_D = 0.3, WALL_D = 14, CAM_BACK = 6.2, EYE = 2.9, W_PX = 1024, SS = 2, GAIN = __MURAL_GAIN__, ONLY = __MURAL_IDS__;
  const { renderer, scene, camera, controls, car, graph } = __mfh;
  const THREE = await import('/node_modules/.vite/deps/three.js' + (performance.getEntriesByType('resource').map((r) => r.name).find((n) => n.includes('/deps/three.js'))?.split('/deps/three.js')[1] ?? ''));
  const { cityStream } = await import('/src/world/cityMap.ts');
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  if (!controls.enabled) document.body.dispatchEvent(new KeyboardEvent('keydown', { code: 'KeyC', bubbles: true }));
  controls.enableDamping = false;
  const out = [];
  for (const { id, edge, t } of __mural.list().filter((m) => ONLY.includes(m.id))) {
    for (const face of ['ab', 'ba']) {
      const e = graph.edges[edge], half = e.width / 2 + graph.map.sidewalk, lat = e.oneWay ? 0 : e.width / 4;
      __mural.open(); // other set pieces' cars would end up in the picture
      const pose = __mural.force(id, face, WALL_D + FACE_D - CAM_BACK);
      const wall = graph.sample(edge, t), dir = [Math.sin(pose.heading), Math.cos(pose.heading)], along = face === 'ab' ? 1 : -1;
      const under = graph.sample(edge, t - (along * (WALL_D + FACE_D - CAM_BACK)) / e.length);
      await cityStream.placeAt(pose.x, pose.z); // the street may be across the city
      car.place(pose.x, pose.z, pose.heading);
      const eye = new THREE.Vector3(pose.x - dir[0] * CAM_BACK, under.y + EYE, pose.z - dir[1] * CAM_BACK);
      const aim = eye.clone().add(new THREE.Vector3(dir[0] * 10, 0, dir[1] * 10));
      const stand = () => (camera.position.copy(eye), controls.target.copy(aim), controls.update());
      stand();
      await wait(4000);
      stand();
      camera.updateMatrixWorld();
      const hidden = [];
      scene.traverse((o) => {
        const drop = o.isSprite || o.isPoints || o === car.model.group || o.name.startsWith('trap-') || o.material?.side === THREE.BackSide || (o.isGroup && o.parent === scene && !o.name);
        if (drop && o.visible) hidden.push(o), (o.visible = false);
      });
      const w = W_PX * SS, h = Math.round((W_PX * H) / (2 * half)) * SS;
      const target = new THREE.WebGLRenderTarget(w, h, { type: THREE.FloatType, depthBuffer: true });
      const was = { p: camera.projectionMatrix.clone(), color: renderer.getClearColor(new THREE.Color()), alpha: renderer.getClearAlpha(), auto: renderer.autoClear, bg: scene.background };
      // the face's rectangle seen from the lane: the viewer stands `lat` right of the wall's middle
      const base = wall.y - eye.y;
      camera.projectionMatrix.makePerspective(-half - lat, half - lat, base + H, base, WALL_D, 3000, camera.coordinateSystem);
      camera.projectionMatrixInverse.copy(camera.projectionMatrix).invert();
      scene.background = null;
      renderer.setClearColor(0, 0);
      renderer.autoClear = true;
      renderer.setRenderTarget(target);
      renderer.clear();
      renderer.render(scene, camera);
      const px = new Float32Array(w * h * 4);
      renderer.readRenderTargetPixels(target, 0, 0, w, h, px);
      renderer.setRenderTarget(null);
      target.dispose();
      camera.projectionMatrix.copy(was.p);
      camera.projectionMatrixInverse.copy(was.p).invert();
      renderer.setClearColor(was.color, was.alpha);
      renderer.autoClear = was.auto;
      scene.background = was.bg;
      for (const o of hidden) o.visible = true;
      const ow = w / SS, oh = h / SS, img = new Uint8Array(ow * oh * 4), top = [];
      const enc = (c) => Math.round(255 * Math.min(1, c <= 0.0031308 ? c * 12.92 : 1.055 * c ** (1 / 2.4) - 0.055));
      for (let y = 0; y < oh; y++) for (let x = 0; x < ow; x++) {
        const sum = [0, 0, 0, 0];
        for (let k = 0; k < SS * SS; k++) {
          const i = ((h - 1 - (y * SS + ((k / SS) | 0))) * w + x * SS + (k % SS)) * 4, a = px[i + 3] > 0.5 ? 1 : 0;
          for (let c = 0; c < 3; c++) sum[c] += px[i + c] * a;
          sum[3] += a;
        }
        const o = (y * ow + x) * 4;
        for (let c = 0; c < 3; c++) img[o + c] = sum[3] ? enc(Math.max(0, sum[c]) / sum[3] / GAIN) : 0;
        img[o + 3] = (255 * sum[3]) / (SS * SS);
        if (sum[3] && x % 8 === 0) top.push(Math.max(sum[0], sum[1], sum[2]) / sum[3]);
      }
      top.sort((a, b) => a - b);
      let bin = '';
      for (let i = 0; i < img.length; i += 32768) bin += String.fromCharCode(...img.subarray(i, i + 32768));
      out.push({ id, face, w: ow, h: oh, light: [0.5, 0.99, 0.999].map((q) => +top[Math.floor(q * (top.length - 1))].toFixed(2)), data: btoa(bin) });
    }
  }
  return out;
})()
