// Page logic: the four modes, the camera, the curtain and the controls. The robot itself is in robot.js.
{
const $ = id => document.getElementById(id), T = window.THREE;
const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
const clamp = (v, a, b) => Math.min(b, Math.max(a, v)), mix = (a, b, t) => a + (b - a) * t, ease = t => t * t * (3 - 2 * t);

// ------------------------------------------------------------------ texts and data
const STEPS = [
  ['Build the drive unit', 'Press the bearing into the arm and roll two O-rings onto the roller. Push the motor shaft into the roller, then fix it with a zip tie and one M3 x 12 screw.'],
  ['Hang it in the body', 'The body lies upside down. The arm drops into two saddles and swings freely there.'],
  ['Fit the electronics', 'A small board with the 5 V regulator, the motor driver and the controller board. Then the USB-C socket, on two M2.5 screws behind its opening in the wall.'],
  ['Close the cover', 'Two springs stand on cups in the cover and press on the arm. Six M3 x 12 screws close it, two M3 x 16 set the spring force.'],
  ['Turn it over, add the panel', 'The solar panel sits in a tray on the window side, held by two M3 x 12 screws.'],
  ['Build the two yokes', 'Each idler runs on two ball bearings. One 70 mm axle and two nuts hold it in the yoke.'],
  ['Put it on the rod', 'Hold the robot under the rod and drop both yokes over it, into the four sockets.'],
  ['Pin the yokes', 'Four M3 x 20 screws go through the holes that match the rod. Now the springs press the roller against it.'],
  ['Add the battery box', 'Cell, fuse, one-way switch and temperature sensor go in first. The charger board slides into the grooves above them, its USB-C socket up. Two M3 x 12 screws close the cap. Then plug in the USB-C cable at both ends. On the curtain it is longer, up to 1 m.'],
], LAST = STEPS.length - 1;
// node: [[start, end, from, to?], ...] in steps. Hidden before the first start.
const b0 = [0, 0, 0], TRACK = {
  arm: [[0, .01, [0, 0, -80], [0, 0, -80]], [1.4, 1.95, [0, 0, -80]]],
  rollerBearing: [[.05, .22, [0, -45, 0]]], oring1: [[.1, .28, [0, 34, 0]]], oring2: [[.16, .34, [0, -34, 0]]],
  roller: [[.1, .34, [0, 0, 48], [0, 0, 48]], [.36, .52, [0, 0, 48]]], motor: [[.5, .74, [0, 72, 0]]], tie: [[.74, .86, [0, 0, 34]]], rollerScrew: [[.8, .98, [0, -52, 0]]],
  body: [[1, 1.35, [0, 0, 130]]],
  power: [[2, 2.28, [0, 0, -90]]], driver: [[2.22, 2.48, [0, 0, -90]]], xiao: [[2.44, 2.7, [0, 0, -90]]], usb: [[2.68, 2.96, [0, 0, -90]]],
  cable: [[8.3, 8.46, [0, 60, 0]]], plug1: [[8.3, 8.46, [0, 60, 0]]], plug4: [[8.3, 8.46, [0, 60, 0]]],
  cover: [[3, 3.01, [0, 0, -105], [0, 0, -105]], [3.42, 3.76, [0, 0, -105]]],
  preload1: [[3.03, 3.18, [0, 0, -40]]], preload2: [[3.03, 3.18, [0, 0, -40]]], cup1: [[3.1, 3.25, [0, 0, 50]]], cup2: [[3.1, 3.25, [0, 0, 50]]],
  spring1: [[3.2, 3.38, [0, 0, 60]]], spring2: [[3.2, 3.38, [0, 0, 60]]],
  frame: [[4.3, 4.31, [0, -90, 0], [0, -90, 0]], [4.56, 4.78, [0, -90, 0]]], panel: [[4.34, 4.54, [0, -60, 0]]],
  panelScrew1: [[4.76, 4.96, [0, -70, 0]]], panelScrew2: [[4.78, 4.98, [0, -70, 0]]],
  rod: [[6, 6.42, [-460, 0, 0]]],
  pod: [[8, 8.01, [-50, 70, -4], [-50, 70, -4]], [8.46, 8.57, [-50, 70, -4], [0, 0, -26]], [8.57, 8.65, [0, 0, -26]]], box: [[8, 8.01, b0]],
  charger: [[8.13, 8.25, [0, 0, 70]]], cap: [[8.22, 8.33, [0, 0, 90]]],
};
for (const n of ['cell', 'ntc', 'fuse', 'switch']) TRACK[n] = [[8.02, 8.16, [0, 0, 110]]];
for (const n of [1, 2]) { TRACK['capScrew' + n] = [[8.29 + n * .02, 8.4 + n * .02, [0, 0, 50]]]; TRACK['clip' + n] = [[8.32, 8.44, [0, -44, 0]]]; }
for (let i = 1; i <= 6; i++) TRACK['coverScrew' + i] = [[3.72 + i * .02, 3.86 + i * .02, [0, 0, -50]]];
for (const n of [1, 2]) {
  const d = (n - 1) * .08;
  TRACK['yoke' + n] = [[5, 5.01, [0, 0, 120], [0, 0, 120]], [6.48 + d, 6.86 + d, [0, 0, 120]]];
  TRACK['spool' + n] = [[5.02, 5.3, [0, 0, -62], [0, 0, -62]], [5.32 + d, 5.52 + d, [0, 0, -62]]];
  TRACK['idlerBearingA' + n] = [[5.06, 5.26, [0, 34, 0]]]; TRACK['idlerBearingB' + n] = [[5.06, 5.26, [0, -34, 0]]];
  TRACK['axle' + n] = [[5.56 + d, 5.78 + d, [0, -100, 0]]];
  TRACK['nutA' + n] = [[5.8, 5.95, [0, 28, 0]]]; TRACK['nutB' + n] = [[5.8, 5.95, [0, -28, 0]]];
}
for (let i = 1; i <= 4; i++) TRACK['pin' + i] = [[7.02 + i * .05, 7.3 + i * .05, [i < 3 ? -60 : 60, 0, 0]]];

// name, what it does, size, print count or link
const INFO = {
  body: ['Body', 'Holds everything. The plates at both ends push the curtain rings.', '180 × 83 × 37 mm', 1],
  cover: ['Cover', 'Closes the body from below and carries the spring screws.', '160 × 83 × 17 mm', 1],
  arm: ['Swing arm', 'Carries the motor and roller, and lets the springs press them against the rod.', '59 × 56 × 18 mm', 1],
  roller: ['Drive roller', 'Two O-rings grip the rod from below. It sits directly on the motor shaft.', 'Ø 23 mm with O-rings', 1],
  yoke: ['Yoke', 'Goes over the rod and carries the weight. The short one fits 15 to 22 mm rods, the long one 23 to 40 mm.', '61 mm wide, 80 or 95 mm high', 2],
  spool: ['Idler', 'The V shape centres any round rod.', 'Ø 29 × 40 mm', 2],
  cup: ['Spring cup', 'Moves up when you turn the spring screw.', 'Ø 9 × 11 mm', 2],
  frame: ['Panel tray', 'Holds the solar panel, with an air gap to the body.', '135 × 65 × 9 mm', 1],
  box: ['Battery box', 'Holds the cell and the charger. It hangs on the room side of the curtain, in its shade. The round rail on its back takes two clips.', '38 × 32 × 108 mm', 1],
  cap: ['Box cap', 'Two M3 x 12 screws hold it, and it holds the charger board down. The USB-C plug goes in through the middle.', '38 × 24 × 3 mm', 1],
  clip: ['Clips', 'Pushed on from the window side, over the fabric. Two hold the box, the others hold the cable. No holes in the curtain.', '7 × 5 × 12 mm', 8],
  motor: ['Motor with encoder', 'Pololu 298:1 micro gearmotor, 6 V. The encoder counts every turn, so no end switches are needed.', '10 × 12 × 32.5 mm', 'https://www.pololu.com/product/5199'],
  xiao: ['Controller', 'Seeed XIAO ESP32C6 with Wi-Fi and Bluetooth. 15 µA in deep sleep.', '21 × 17.8 mm', 'https://www.seeedstudio.com/Seeed-Studio-XIAO-ESP32C6-p-5884.html'],
  driver: ['Motor driver', 'Pololu DRV8838 carrier, 1.7 A.', '12.7 × 10.2 mm', 'https://www.pololu.com/product/2990'],
  charger: ['Solar charger', 'Adafruit bq25185, in the battery box. Its USB-C socket is the socket of the box: whatever you plug in there meets the charger and never the bare cell.', '32 × 25 mm', 'https://www.adafruit.com/product/6091'],
  cell: ['Battery', 'One 18650 lithium cell with its own protection circuit. It must not charge above 45 °C, so it hangs in the shade and not in the robot. Never solder directly onto a cell.', 'Ø 18.4 × 69 mm', 'https://www.adafruit.com/product/1781'],
  cable: ['USB-C cable', 'An ordinary USB-C to USB-C cable, marked 5 A or 100 W. It unplugs at both ends. In the sun it takes power down to the battery box, at other times up to the robot. It is shown at 1 m, which needs a rod 2.75 m above the floor. For a lower rod take 0.5 m.', 'Ø 3.8 mm, up to 1 m', 0],
  fuse: ['Fuse', '3 A, in the plus wire next to the cell. It is there for a short circuit in the box.', 'Ø 2.8 × 7.1 mm', 'https://www.littelfuse.com/products/fuses/axial-radial-thru-hole-fuses/pico-fuses/251/251003.aspx'],
  ntc: ['Temperature sensor', '6.8 k NTC, taped to the cell. With it the charger stops by itself at about 45 °C and at about −4 °C.', '', 'https://www.vishay.com/en/product/29049/'],
  switch: ['One-way switch', 'Lets the cell feed the robot, but keeps the 5 V on the cable away from the cell.', '12 × 9 × 3 mm on its adapter', 'https://www.analog.com/en/products/max40200.html'],
  usb: ['USB-C socket', 'Adafruit #4090, behind an opening in the robot. A phone charger plugged in here only runs the robot.', '20 × 14 × 5 mm', 'https://www.adafruit.com/product/4090'],
  power: ['5 V regulator', 'Keeps the panel from putting more than about 5 V on the cable. A second one-way switch next to it lets the robot turn the panel off for a moment to read the battery.', '25 × 20 mm, soldered by hand', 'https://www.microchip.com/en-us/product/MCP1702'],
  panel: ['Solar panel', '6 V, 1 W, faces the glass.', '110 × 60 × 3 mm', 0],
  oring: ['O-rings', 'Rubber, 70 Shore. The rod sits between the two.', '16 × 3 mm, 2 pieces', 0],
  bearing: ['Ball bearings 623ZZ', 'Four in the idlers, one at the end of the roller.', '3 × 10 × 4 mm, 5 pieces', 0],
  spring: ['Springs', 'Together they press the roller with 20 to 28 N. The right stiffness is still to be confirmed.', 'Ø 8 to 9 × 25 mm, 2 pieces', 0],
  screw: ['Screws and axles', 'M3 in 12, 16 and 20 mm, two M2.5 x 6 for the USB-C socket, and two 70 mm axles.', '', 0],
  tie: ['Zip tie', 'Holds the motor in its cradle.', 'up to 3 mm wide', 0],
};
const keyOf = name => {
  if (/Bearing/.test(name)) return 'bearing'; if (/Screw|pin|preload|axle|nut/.test(name)) return 'screw';
  if (/^plug/.test(name)) return 'cable'; // the plugs belong to the cable
  return name.replace(/\d+$/, '');
};

// ------------------------------------------------------------------ the static part of the page
{
  const li = k => { const i = INFO[k], n = typeof i[3] === 'number' && i[3] > 1 ? `${i[3]} × ` : ''; const name = typeof i[3] === 'string' ? `<a href="${i[3]}">${i[0]}</a>` : i[0]; return `<li><strong>${n}${name}</strong><p>${i[1]} ${i[2] ? `<span class="nb">${i[2]}.</span>` : ''}</p><button class="btn" data-part="${k}" aria-label="Show ${i[0]} in 3D">Show</button></li>`; };
  $('printed').innerHTML = ['body', 'cover', 'arm', 'roller', 'yoke', 'spool', 'cup', 'frame', 'box', 'cap', 'clip'].map(li).join('');
  $('bought').innerHTML = ['motor', 'xiao', 'driver', 'power', 'usb', 'cable', 'charger', 'cell', 'switch', 'fuse', 'ntc', 'panel', 'oring', 'bearing', 'spring', 'screw'].map(li).join('');
  $('bars').innerHTML = [['South', 124], ['East', 64], ['West', 64], ['North', 14]].map(([n, v]) => `<div class="bar${v < 19.7 ? ' low' : ''}"><b>${n}</b><div><i style="width:${v / 200 * 100}%"></i><u style="left:${19.7 / 200 * 100}%"></u><span style="left:${Math.max(v, 19.7) / 200 * 100}%">${v} mAh</span></div></div>`).join('');
}

async function load() {
  if (!T || !T.OrbitControls) throw new Error('The 3D library did not load.');
  const res = await fetch('parts.json'); if (!res.ok) throw new Error('The 3D parts did not load.');
  const total = 651, rd = res.body.getReader(), chunks = []; let got = 0;
  for (;;) { const { done, value } = await rd.read(); if (done) break; chunks.push(value); got += value.length; $('waitText').textContent = `Loading the 3D parts: ${Math.round(got / 1000)} of ${total} KB`; $('waitBar').style.width = Math.min(100, got / total / 10) + '%'; }
  return Object.fromEntries(JSON.parse(await new Blob(chunks).text()).map(p => [p.name, p]));
}

function start(meshes, saved) {
  const canvas = $('view'), stage = $('stage');
  T.ColorManagement.legacyMode = false; // hex colours are sRGB
  const gl = new T.WebGLRenderer({ canvas, antialias: true, alpha: true });
  gl.outputEncoding = T.sRGBEncoding; gl.shadowMap.enabled = true; gl.shadowMap.type = T.PCFSoftShadowMap; gl.localClippingEnabled = true;
  const scene = new T.Scene(), cam = new T.PerspectiveCamera(32, 1, 10, 9000); cam.up.set(0, 0, 1);
  const pm = new T.PMREMGenerator(gl), room = new T.RoomEnvironment(); room.rotation.x = Math.PI / 2; scene.environment = pm.fromScene(room, .04).texture;
  const hemi = new T.HemisphereLight(0xeaf6ff, 0xa9bccb, .22); hemi.position.set(0, 0, 1);
  const sun = new T.DirectionalLight(0xfff1d6, .66); sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); sun.shadow.bias = -.0004; sun.shadow.normalBias = .5;
  const fill = new T.DirectionalLight(0xffffff, .34); fill.position.set(350, 900, 500);
  scene.add(hemi, sun, sun.target, fill);
  const sunAt = (x, y, z, size) => { sun.position.set(x - 260, y - 620, z + 560); sun.target.position.set(x, y, z); const c = sun.shadow.camera; if (c.right !== size) { c.left = c.bottom = -size; c.right = c.top = size; c.near = 50; c.far = 2600; c.updateProjectionMatrix(); } };

  // wheel scrolls the page; pinch, ctrl + wheel and the buttons zoom
  stage.addEventListener('wheel', e => { if (!e.ctrlKey) e.stopPropagation(); }, { capture: true });
  const orbit = new T.OrbitControls(cam, canvas); orbit.enablePan = false; orbit.enableDamping = true; orbit.dampingFactor = .12; orbit.minDistance = 120; orbit.maxDistance = 5200; canvas.style.touchAction = 'pan-y';

  // -------------------------------------------------------------- objects
  const A = makeRobot(meshes), B = makeRobot(meshes); scene.add(A.root, B.root);
  const rodMat = new T.MeshStandardMaterial({ color: 0x8d979f, metalness: .75, roughness: .34 }), bandMat = new T.MeshStandardMaterial({ color: 0x2d3942, roughness: .7 });
  const unitRod = new T.CylinderGeometry(1, 1, 1, 64).rotateZ(Math.PI / 2);
  const rod = new T.Mesh(unitRod, rodMat); rod.castShadow = rod.receiveShadow = true;
  const rodG = new T.Group(); rodG.name = 'rod'; rodG.userData = { off: new T.Vector3() }; rodG.add(rod); scene.add(rodG);
  const rodCut = new T.Mesh(unitRod, new T.MeshBasicMaterial({ color: 0x1a6fb3, side: T.BackSide })); rod.add(rodCut);
  const bands = Array.from({ length: 7 }, () => { const m = new T.Mesh(unitRod, bandMat); rodG.add(m); return m; });

  const win = new T.Group(); scene.add(win);
  {
    const wallMat = new T.MeshStandardMaterial({ color: 0xf6f3ea, roughness: .95, envMapIntensity: .55 });
    const s = new T.Shape([[-2600, -2100], [2600, -2100], [2600, 900], [-2600, 900]].map(p => new T.Vector2(...p))), h = new T.Path([[-960, -1330], [960, -1330], [960, 70], [-960, 70]].map(p => new T.Vector2(...p))); s.holes.push(h);
    const wall = new T.Mesh(new T.ShapeGeometry(s).rotateX(Math.PI / 2), wallMat); wall.rotation.z = 0; wall.position.y = -150;
    const n = new T.Vector3(); n.fromBufferAttribute(wall.geometry.attributes.normal, 0); if (n.y < 0) { wall.geometry.index.array.reverse(); wall.geometry.computeVertexNormals(); }
    wall.receiveShadow = true;
    const frame = new T.Group(), fm = new T.MeshStandardMaterial({ color: 0xffffff, roughness: .5 });
    for (const [x, z, w, hh] of [[0, 45, 1920, 50], [0, -1305, 1920, 50], [-935, -630, 50, 1400], [935, -630, 50, 1400], [0, -630, 44, 1400]]) { const m = new T.Mesh(new T.BoxGeometry(w, 50, hh), fm); m.position.set(x, -178, z); m.castShadow = true; frame.add(m); }
    win.add(wall, frame); win.userData = { wall, frame };
    for (const x of [-1140, 1140]) { const e = new T.Mesh(new T.SphereGeometry(24, 32, 20), rodMat), br = new T.Mesh(new T.CylinderGeometry(6, 6, 150, 20), rodMat); e.position.x = x; br.position.set(x * .965, -75, 0); e.castShadow = true; win.add(e, br); }
  }
  const peg = new T.Group(); { const m = new T.MeshStandardMaterial({ color: 0xd6212f, roughness: .5 }), c = new T.Mesh(new T.CylinderGeometry(20, 20, 16, 40).rotateZ(Math.PI / 2), m), t = new T.Mesh(new T.BoxGeometry(16, 12, 62), m); t.position.z = -32; peg.add(c, t); c.castShadow = t.castShadow = true; } win.add(peg);

  // -------------------------------------------------------------- curtain: 8 rings, pushed by the robot and pulled by the fabric
  const HALF = 93, FIX = -1062, GMIN = 12, GMAX = 146, WRAP = 190, OPEN = FIX + 6 * GMIN + HALF, SHUT = -8 - HALF;
  const ringGeo = new T.TorusGeometry(19.5, 2.2, 14, 44).rotateY(Math.PI / 2), clipGeo = new T.BoxGeometry(5, 7, 14);
  function Curtain(sign) {
    const X = []; for (let i = 0; i < 8; i++) X.push(FIX + (7 - i) * GMIN);
    const ringMat = new T.MeshStandardMaterial({ color: 0xe9edf0, metalness: .6, roughness: .3 });
    const rings = X.map(() => { const g = new T.Group(), r = new T.Mesh(ringGeo, ringMat), c = new T.Mesh(clipGeo, ringMat); r.position.z = 12.5 - 17.3; c.position.z = -31; r.castShadow = true; g.add(r, c); win.add(g); return g; });
    const ROWS = 12, zs = Array.from({ length: ROWS }, (_, r) => -36 - 1330 * (r / (ROWS - 1)) ** 1.5);
    const sheet = cols => {
      const g = new T.BufferGeometry(); g.setAttribute('position', new T.BufferAttribute(new Float32Array(cols * ROWS * 3), 3)); const ix = [];
      for (let r = 0; r < ROWS - 1; r++) for (let c = 0; c < cols - 1; c++) { const a = r * cols + c; ix.push(a, a + 1, a + cols, a + 1, a + cols + 1, a + cols); }
      g.setIndex(ix); const m = new T.Mesh(g, new T.MeshStandardMaterial({ color: 0xd3bf9b, roughness: .95, side: T.DoubleSide, transparent: true, opacity: .93, envMapIntensity: .5 }));
      m.castShadow = m.receiveShadow = true; m.frustumCulled = false; win.add(m); return { m, g, cols };
    };
    const front = sheet(45), back = sheet(6 * 14 + 1);
    const sway = (y, t, c, soften) => y * (1 - soften * t) + Math.sin(t * 5 + c * .45) * 5 * t;
    const fill = (s, pts, soften) => {
      const p = s.g.attributes.position;
      for (let r = 0; r < ROWS; r++) { const t = r / (ROWS - 1); for (let c = 0; c < s.cols; c++) { const [u, y, w] = pts[c]; p.setXYZ(r * s.cols + c, sign * u, sway(y, t, c, soften), zs[r] - (r ? 0 : w || 0)); } }
      p.needsUpdate = true; s.g.computeVertexNormals();
    };
    return {
      X, front, back,
      // height z on the front fabric, 30 mm to the right of the robot's middle: there it is always at the same distance
      y(z) { let r = 0; while (r < ROWS - 2 && zs[r + 1] > z) r++; const at = r => sway(68, r / (ROWS - 1), 44 * (sign > 0 ? 5 : 6) / 9, .25); return mix(at(r), at(r + 1), clamp((zs[r] - z) / (zs[r] - zs[r + 1]), 0, 1)); },
      update(u) {
        X[0] = clamp(X[0], u + HALF, X[1] + WRAP); X[0] = Math.max(X[0], u + HALF);
        X[1] = clamp(X[1], X[0] - WRAP, u - HALF);
        for (let i = 2; i < 8; i++) X[i] = i === 7 ? FIX : Math.max(FIX + (7 - i) * GMIN, clamp(X[i], X[i - 1] - GMAX, X[i - 1] - GMIN));
        rings.forEach((r, i) => r.position.x = sign * X[i]);
        const cv = new T.CatmullRomCurve3([[X[0] + 5, 44], [X[0] + 4, 24], [X[0], 0], [X[0] - 5, 32], [u + 78, 59], [u + 30, 68], [u - 30, 68], [u - 78, 59], [X[1] + 5, 32], [X[1], 0]].map(([a, b]) => new T.Vector3(a, b, 0)), false, 'centripetal');
        fill(front, Array.from({ length: 45 }, (_, i) => { const q = cv.getPoint(i / 44); return [q.x, q.y, Math.abs(q.x - u) < 80 ? 4 : 0]; }), .25);
        const pts = [];
        for (let i = 1; i < 7; i++) { const g = X[i] - X[i + 1], amp = Math.sqrt(Math.max(0, 178 ** 2 - g * g)) / 2.25; for (let c = i === 1 ? 0 : 1; c <= 14; c++) { const s = c / 14; pts.push([mix(X[i], X[i + 1], s), Math.sin(s * Math.PI) * amp * (i % 2 ? .8 : -.62), Math.sin(s * Math.PI) * 9]); } }
        fill(back, pts, -.12);
      },
    };
  }
  const curtA = Curtain(1), curtB = Curtain(-1), BOX_END = -1098; // lower end of the battery boxes, from the rod's axis
  B.hang(curtB.y, BOX_END);

  // -------------------------------------------------------------- state
  const S = { mode: '', view: 'close', speed: 5, loop: !calm, demo: false, time: 0, play: !calm, until: LAST + 1, lastStep: -1, pull: 1, d: 25, cut: 'side', part: '', roll: 0, wait: 0 };
  const bots = [{ R: A, u: OPEN, v: 0, goal: OPEN, c: curtA, sign: 1, msg: '' }, { R: B, u: OPEN, v: 0, goal: OPEN, c: curtB, sign: -1, msg: '' }];
  const PEG = -520;
  for (const b of bots) b.c.update(b.u);

  // -------------------------------------------------------------- camera
  const fly = { on: false, t: 0, p0: new T.Vector3(), p1: new T.Vector3(), q0: new T.Vector3(), q1: new T.Vector3() };
  const wide = () => Math.max(1, { window: 1.25, assembly: .95, exploded: 1.12, grip: S.cut === 'end' ? .8 : 1.3 }[S.mode] / cam.aspect);
  function look(pos, at, now) {
    fly.p0.copy(cam.position); fly.q0.copy(orbit.target); fly.q1.set(...at); fly.p1.set(...pos).sub(fly.q1).multiplyScalar(wide()).add(fly.q1);
    fly.t = 0; fly.on = true; if (now || calm) { fly.on = false; cam.position.copy(fly.p1); orbit.target.copy(fly.q1); }
  }
  canvas.addEventListener('pointerdown', () => fly.on = false);
  function home(now) {
    if (S.mode === 'window') { const x = bots[0].u; S.view === 'whole' ? look([220, 2850, -160], [0, 0, -575], now) : S.view === 'room' ? look([x + 620, 2240, -70], [x + 10, 0, -575], now) : look([x + 400, -640, 270], [x + 20, 0, -36], now); }
    else if (S.mode === 'assembly') camStep(Math.min(LAST, Math.floor(S.time)), now);
    else if (S.mode === 'exploded') look([405, (ROOMSIDE.has(S.part) ? 1 : -1) * 565, 215], [-46, 0, -48], now);
    else S.cut === 'side' ? look([30, -350, 46], [0, 0, -14], now) : look([330, -34, 46], [0, 6, -18], now);
  }
  const ROOMSIDE = new Set(['motor', 'cable', 'usb', 'driver', 'xiao', 'tie']); // parts hidden behind the body from the window side
  const CAMS = [[[210, 300, 260], [0, 8, 60]], [[300, 420, 330], [0, 0, 20]], [[260, 330, 400], [10, 0, 20]], [[330, 430, 340], [0, 0, 30]], [[330, -560, 190], [0, -20, -20]], [[360, -560, 260], [0, 0, 60]], [[380, -600, 230], [0, 0, 30]], [[360, -520, 210], [0, 0, 0]], [[520, 420, 50], [10, 34, -104]]];
  const NEAR = [.56, .66, .66, .8, .72, .84, .82, .7, .9], camStep = (i, now) => look(CAMS[i][0].map((v, k) => mix(CAMS[i][1][k], v, NEAR[i])), CAMS[i][1], now);
  $('zin').onclick = () => zoom(.8); $('zout').onclick = () => zoom(1.25); $('zreset').onclick = () => home();
  const zoom = k => { fly.on = false; cam.position.sub(orbit.target).multiplyScalar(k).add(orbit.target); };

  // -------------------------------------------------------------- labels
  const LABELS = {
    window: [['Solar panel', () => A.nodes.panel, [10, -43, -20]], ['Ring 1', () => curtA.X[0], [0, 0, 13]], ['Ring 2', () => curtA.X[1], [0, 0, -24]], ['Bumper pushes the ring', () => A.nodes.body, [90, -8, -8]], ['Clip over fabric and cable', () => A.nodes.cable, [30, 62, -231]]],
    room: [['USB-C at the robot', () => A.nodes.plug4, [6, 4, 0]], ['USB-C cable, 1 m', () => A.nodes.cable, [30, 66, -470]], ['USB-C at the battery box', () => A.nodes.plug1, [6, 0, 9]], ['Battery and charger, in the shade', () => A.nodes.box, [12, 6, 22]]],
    exploded: ['body:Body:-52,-33,-9', 'cover:Cover:60,-33,-35', 'frame:Panel tray:58,-40,-6', 'panel:Solar panel:30,-42,-50', 'motor:Motor with encoder:4,40,3', 'arm:Swing arm:-30,-14,-4', 'cell:Battery cell:-9,-2,44', 'box:Battery box:-12,-10,40', 'clip1:Clips:-3,-4,6', 'xiao:Controller:3,0,8', 'charger:Charger with USB-C:-14,-2,-6', 'power:5 V regulator:12,-9,-2', 'yoke1:Yoke:-6,-30,-30', 'spool1:Idler:0,-16,8', 'spring2:Springs:0,-4,12'].map(s => { const [n, t, p] = s.split(':'); return [t, () => A.nodes[n], p.split(',').map(Number)]; }),
    side: [['Idler on two bearings', () => A.nodes.spool2, [10, -20, 4]], ['O-ring grips the rod', () => A.nodes.roller, [4, -8, 11]], ['Springs push the arm up', () => A.nodes.spring2, [2, -4, 5]], ['Arm pivots here', () => A.nodes.arm, [-32, -20, -4]]],
    end: [['The rod sits between two O-rings', () => A.nodes.roller, [8, 7, 10]], ['V-shaped idler centres it', () => A.nodes.spool1, [14, 12, 2]]],
  };
  let tags = [];
  function setLabels(key) { $('labels').textContent = ''; tags = (LABELS[key] || []).map(([text, of, p]) => { const e = document.createElement('span'); e.textContent = text; $('labels').append(e); return { e, of, p: new T.Vector3(...p), w: e.offsetWidth }; }); }
  const tmp = new T.Vector3();
  function drawLabels() {
    const W = stage.clientWidth, H = stage.clientHeight, few = W < 560, used = [];
    tags.forEach((t, i) => {
      const o = t.of(); if (typeof o === 'number') tmp.set(o, 0, 0).add(t.p); else { tmp.copy(t.p); o.localToWorld(tmp); }
      tmp.project(cam); const x = (tmp.x + 1) / 2 * W, y = (1 - tmp.y) / 2 * H;
      const left = x < W * .46 && x - 18 - t.w > 4, x0 = left ? x - t.w - 22 : x, off = tmp.z > 1 || x < 4 || x0 + 18 + t.w > W || y < 10 || y > H - 60 || (few && S.mode === 'exploded' && i % 2) || used.some(q => Math.abs(q[1] - y) < 24 && x0 < q[0] + q[2] + 22 && q[0] < x0 + t.w + 22);
      t.e.style.opacity = off ? 0 : 1; if (!off) used.push([x0, y, t.w]); t.e.className = left ? 'l' : '';
      t.e.style.transform = `translate(${(left ? x - 14 - t.w : x + 14).toFixed(1)}px,${(y - 12).toFixed(1)}px)`;
    });
  }

  // -------------------------------------------------------------- picking and highlighting a part
  let lit = []; const hot = new Map();
  function light(key) {
    for (const [m, mat] of lit) m.material = mat; lit = []; S.part = key;
    if (key) for (const n in A.nodes) if (keyOf(n) === key) A.nodes[n].children.forEach(c => c.traverse(m => {
      if (!m.isMesh || m.name === 'cut') return; let p = m, own = true; while (p && p !== A.nodes[n]) { if (A.nodes[p.name] === p) own = false; p = p.parent; } if (!own) return;
      lit.push([m, m.material]); if (!hot.has(m.material)) { const h = m.material.clone(); h.emissive = new T.Color(0xff5a00); h.emissiveIntensity = .55; hot.set(m.material, h); } m.material = hot.get(m.material);
    }));
    const i = INFO[key], box = $('partText'); box.textContent = '';
    if (!i) { box.textContent = 'Tap a part to see what it does.'; return; }
    const b = document.createElement('b'); b.textContent = i[0] + '. '; box.append(b, `${i[1]} ${i[2] ? i[2] + '. ' : ''}`);
    if (typeof i[3] === 'string') { const a = document.createElement('a'); a.href = i[3]; a.textContent = 'Maker page'; box.append(a); } else if (i[3]) box.append(`Printed, ${i[3]} ${i[3] > 1 ? 'pieces' : 'piece'}.`);
  }
  const ray = new T.Raycaster(); let down = null;
  canvas.addEventListener('pointerdown', e => down = [e.clientX, e.clientY]);
  canvas.addEventListener('pointerup', e => {
    if (S.mode !== 'exploded' || !down || Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 6) return;
    const r = canvas.getBoundingClientRect(); ray.setFromCamera(new T.Vector2((e.clientX - r.left) / r.width * 2 - 1, 1 - (e.clientY - r.top) / r.height * 2), cam);
    const hit = ray.intersectObject(A.root, true).find(h => { if (!h.object.isMesh || h.object.name === 'cut') return false; for (let o = h.object; o; o = o.parent) if (!o.visible) return false; return true; });
    let o = hit?.object; while (o && A.nodes[o.name] !== o) o = o.parent; light(o ? keyOf(o.name) : '');
  });

  // -------------------------------------------------------------- modes
  const MODES = ['window', 'assembly', 'exploded', 'grip'], press = (sel, test) => document.querySelectorAll(sel).forEach(b => b.setAttribute('aria-pressed', test(b)));
  const sideCut = new T.Plane(new T.Vector3(0, 1, 0), 16), endCut = new T.Plane(new T.Vector3(-1, 0, 0), .5), rodEnd = new T.Plane(new T.Vector3(-1, 0, 0), 15);
  function clip() {
    const on = S.mode === 'grip', p = on ? [S.cut === 'side' ? sideCut : endCut] : null, M = A.M;
    for (const m of [M.shell, M.cover, M.cut, M.shellEdge]) m.clippingPlanes = p;
    const rp = on && S.cut === 'end' ? [rodEnd] : null; rodMat.clippingPlanes = rp; bandMat.clippingPlanes = rp; rodCut.material.clippingPlanes = rp; rodCut.visible = !!rp;
    for (const c of A.shells) c.visible = on;
  }
  const windowLabels = () => ({ close: 'window', room: 'room' })[S.view] || '';
  function setMode(m, now) {
    if (!MODES.includes(m)) m = 'window'; if (m === S.mode) return; S.mode = m; light('');
    for (const k of MODES) { $('pane-' + k).hidden = k !== m; $('tab-' + k).setAttribute('aria-selected', k === m); $('tab-' + k).tabIndex = k === m ? 0 : -1; }
    win.visible = B.root.visible = m === 'window'; A.rest(); if (m === 'window') { A.setRod(25, 0); A.hang(curtA.y, BOX_END); } else A.plugNear(); rodG.visible = true; rodG.userData.off.set(0, 0, 0); clip();
    if (m === 'assembly') { if (S.time >= LAST + .99) S.time = 0; S.lastStep = -1; }
    if (m === 'grip') gripText();
    setLabels(m === 'grip' ? S.cut : m === 'window' ? windowLabels() : m); home(now);
  }
  document.querySelectorAll('[data-mode]').forEach(b => b.onclick = () => { history.replaceState(null, '', '#' + b.dataset.mode); setMode(b.dataset.mode); });
  document.querySelector('.tabs').addEventListener('keydown', e => { const d = { ArrowRight: 1, ArrowLeft: -1 }[e.key]; if (!d) return; const b = $('tab-' + MODES[(MODES.indexOf(S.mode) + d + 4) % 4]); b.focus(); b.click(); });
  addEventListener('hashchange', () => setMode(location.hash.slice(1)));
  document.querySelectorAll('[data-part]').forEach(b => b.onclick = () => { setMode('exploded'); light(b.dataset.part); home(); $('top').scrollIntoView(); });

  // window mode controls
  const go = goal => bots.forEach(b => { b.goal = goal; b.msg = ''; });
  const user = () => { S.loop = S.demo = false; };
  $('close').onclick = () => { user(); go(SHUT); }; $('open').onclick = () => { user(); go(OPEN); };
  $('stop').onclick = () => { user(); bots.forEach(b => { if (b.goal !== b.u) { b.goal = b.u; b.v = 0; b.msg = 'Stopped by you.'; } }); };
  $('speed').onclick = e => { S.speed = S.speed === 5 ? 1 : 5; e.target.setAttribute('aria-pressed', S.speed === 5); };
  const setBlock = on => { S.block = on; $('block').setAttribute('aria-pressed', on); $('block').textContent = on ? 'Remove the block' : 'Block one curtain'; };
  $('block').onclick = () => { const on = !S.block; user(); if (on && curtA.X[0] > PEG - 14) { S.demo = true; go(OPEN); } else go(SHUT); setBlock(on); };
  document.querySelectorAll('[data-view]').forEach(b => b.onclick = () => { S.view = b.dataset.view; press('[data-view]', x => x.dataset.view === S.view); setLabels(windowLabels()); home(); });
  press('[data-view]', x => x.dataset.view === S.view); setBlock(false);

  function runWindow(dt) {
    if (S.demo && bots[0].u <= OPEN + 1) { S.demo = false; go(SHUT); }
    peg.visible = S.block && !S.demo; peg.position.x = PEG;
    for (const b of bots) {
      const left = b.goal - b.u, dir = Math.sign(left), creep = b.goal === OPEN && Math.abs(left) < 15 ? .4 : 1, top = 50 * creep;
      if (Math.abs(left) < .4) { b.u = b.goal; b.v = 0; } else {
        b.v = mix(b.v, dir * top, 1 - Math.exp(-dt * S.speed / .12)); let step = b.v * dt * S.speed; if (Math.abs(step) > Math.abs(left)) step = left;
        const lim = b.sign > 0 && peg.visible ? PEG - 14 - HALF : Infinity;
        if (dir > 0 && b.u <= lim && b.u + step > lim) { b.u = lim - 3; b.goal = b.u; b.v = 0; b.msg = 'Blocked. The motor stopped after about 0.3 s and stepped back 3 mm.'; } else b.u += step;
      }
      b.c.update(b.u); b.R.root.position.x = b.sign * b.u; b.R.setSpin(b.sign * b.u);
    }
    const idle = bots.every(b => b.u === b.goal);
    if (S.loop) { S.wait = idle ? S.wait + dt : 0; if (S.wait > 1.6) { S.wait = 0; go(bots[0].u === OPEN ? SHUT : OPEN); } }
    const b = bots[0], pct = Math.round((1 - (b.u - OPEN) / (SHUT - OPEN)) * 100), v = Math.abs(b.v);
    const txt = b.msg ? `${b.msg} Now ${pct} % open.` : idle ? (pct > 50 ? 'Open. The robots sleep until the next schedule, light change or button press.' : 'Closed. The front bumper keeps ring 1 at the middle.') : `${b.goal > b.u ? 'Closing: the front bumper pushes ring 1' : 'Opening: the rear bumper pushes ring 2'}. ${pct} % open, about ${Math.round(v / 10) * 10} mm/s, roller ${Math.round(v / 10) * 10 * 60 / 71 | 0} rpm (estimate).`;
    if ($('status').textContent !== txt) $('status').textContent = txt;
    // the fabric in front of the robot fades when you look from the room
    const f = clamp((cam.position.y + 100) / 400, 0, 1), near = S.view === 'whole' ? .55 : .24;
    for (const c of [curtA, curtB]) { c.front.m.material.opacity = mix(.95, near, f); c.front.m.material.depthWrite = f < .5; c.front.m.castShadow = f < .5; }
    win.userData.frame.visible = cam.position.y > -150;
    const [sx, sz, size] = { whole: [0, -500, 1300], room: [b.u, -560, 820] }[S.view] || [b.u, -60, 420]; sunAt(sx, 0, sz, size);
  }

  // assembly controls
  const showTime = () => { const i = Math.min(LAST, Math.floor(S.time)); $('time').value = S.time; if (i === S.lastStep) return; S.lastStep = i; $('timeOut').textContent = `${i + 1} of ${LAST + 1}`; const p = $('stepText'); p.textContent = ''; const b = document.createElement('b'); b.textContent = STEPS[i][0] + '. '; p.append(b, STEPS[i][1]); if (S.mode === 'assembly') camStep(i); };
  const setPlay = on => { S.play = on; $('play').textContent = on ? 'Pause' : S.time >= LAST + .99 ? 'Play again' : 'Play'; };
  $('play').onclick = () => { if (S.time >= LAST + .99) S.time = 0; S.until = LAST + 1; setPlay(!S.play); };
  // Next and Back play one step and stop at its end
  const playStep = i => { i = clamp(i, 0, LAST); S.until = i + .995; S.time = calm ? S.until : i; setPlay(!calm); showTime(); };
  $('next').onclick = () => { playStep(Math.floor(S.time) + 1); };
  $('prev').onclick = () => { playStep(Math.floor(S.time) - 1); };
  $('time').oninput = e => { setPlay(false); S.time = +e.target.value; showTime(); };
  function offsetAt(track, t, out) {
    let seg = track[0]; for (const s of track) if (t >= s[0]) seg = s;
    const f = ease(clamp((t - seg[0]) / (seg[1] - seg[0]), 0, 1)), to = seg[3] || b0; return out.set(...seg[2].map((v, i) => mix(v, to[i], f)));
  }
  function runAssembly(dt) {
    if (S.play) { S.time = Math.min(S.until, S.time + dt / 4.2); if (S.time >= S.until) setPlay(false); }
    showTime(); const t = S.time;
    for (const n in A.nodes) { const g = A.nodes[n], tr = TRACK[n]; if (!tr) { g.visible = true; continue; } g.visible = t >= tr[0][0]; offsetAt(tr, t, g.userData.off); }
    rodG.visible = t >= 6; offsetAt(TRACK.rod, t, rodG.userData.off);
    A.flip.rotation.x = Math.PI * (1 - ease(clamp((t - 4) / .3, 0, 1)));
    const roll = t > 8.66 ? Math.sin((t - 8.66) / .34 * Math.PI * 2) * 34 : 0; // it only drives once the battery is plugged in
    A.root.position.x = roll; A.setSpin(roll); sunAt(0, 0, 0, 330);
  }

  // all parts
  $('pull').oninput = e => { S.pull = e.target.value / 100; $('pullOut').textContent = e.target.value + ' %'; };
  let pulled = 0;
  function runExploded(dt) { pulled = calm ? S.pull : mix(pulled, S.pull, 1 - Math.exp(-dt * 5)); for (const n in A.nodes) A.nodes[n].userData.off.copy(A.nodes[n].userData.ex).multiplyScalar(pulled); A.root.position.x = 0; A.setSpin(0); sunAt(0, 0, -30, 380); }

  // grip and rod size
  const gripText = () => { const f = FIT(S.d), p = $('gripText'); p.textContent = ''; const b = document.createElement('b'); b.textContent = `${S.d} mm rod: ${f.yoke === 'L' ? 'long' : 'short'} yoke, pin hole ${f.hole} mm below the axle. `; p.append(b, `The spring arm takes up the rest (${Math.abs(f.rz).toFixed(1)} mm ${f.rz < 0 ? 'down' : 'up'} from its middle position).`); $('rodOut').textContent = S.d + ' mm'; };
  $('rod').oninput = e => { S.d = +e.target.value; gripText(); };
  document.querySelectorAll('[data-cut]').forEach(b => b.onclick = () => { S.cut = b.dataset.cut; press('[data-cut]', x => x.dataset.cut === S.cut); clip(); setLabels(S.cut); home(); }); press('[data-cut]', x => x.dataset.cut === S.cut);
  function runGrip(dt) {
    if (!calm) S.roll += dt * 22; A.root.position.x = 0; A.setSpin(S.roll); const end = S.cut === 'end';
    for (const n of ['panel', 'panelScrew1', 'panelScrew2', 'pin1', 'pin3', 'nutB1', 'nutB2', 'coverScrew1', 'coverScrew2']) A.nodes[n].visible = end; // in front of the side cut
    for (const n of ['power', 'usb', 'xiao', 'driver', 'yoke2', 'panelScrew2', 'pin3', 'pin4', 'coverScrew2', 'coverScrew4', 'coverScrew6']) A.nodes[n].visible = !end && A.nodes[n].visible !== false || (!end && ['power', 'usb', 'xiao', 'driver', 'yoke2', 'pin4', 'coverScrew4', 'coverScrew6'].includes(n));
    for (const n of ['cable', 'plug1', 'plug4']) A.nodes[n].visible = !end; A.nodes.pod.visible = A.nodes.panel.visible = false; sunAt(0, 0, 0, 260);
  }

  // -------------------------------------------------------------- frame loop
  let dShown = 25, last = performance.now(), seen = true, dark = null;
  const ro = new ResizeObserver(() => { const w = stage.clientWidth, h = stage.clientHeight; gl.setPixelRatio(Math.min(devicePixelRatio || 1, 2)); gl.setSize(w, h, false); cam.aspect = w / h; cam.updateProjectionMatrix(); }); ro.observe(stage);
  const io = new IntersectionObserver(e => seen = e[0].isIntersecting); io.observe(stage);
  const follow = { x: bots[0].u };
  function frame(dt) {
    const d = S.mode === 'grip' ? S.d : 25; dShown = calm ? d : mix(dShown, d, 1 - Math.exp(-dt * 9)); const smooth = calm ? 1 : 1 - Math.exp(-dt * 9);
    A.setRod(d, smooth); if (S.mode === 'window') B.setRod(25);
    ({ window: runWindow, assembly: runAssembly, exploded: runExploded, grip: runGrip })[S.mode](dt);
    A.pose(); if (S.mode === 'window') B.pose();
    const long = S.mode === 'window'; rod.scale.set(long ? 2260 : 330, dShown / 2, dShown / 2); rodG.position.copy(rodG.userData.off);
    bands.forEach((m, i) => { m.visible = S.mode === 'grip'; m.scale.set(3, dShown / 2 + .12, dShown / 2 + .12); m.position.x = 165 - ((i * 47 + S.roll) % 329); });
    if (S.mode === 'window' && S.view !== 'whole') { const dx = bots[0].u - follow.x; cam.position.x += dx; orbit.target.x += dx; for (const k of ['p0', 'p1', 'q0', 'q1']) fly[k].x += dx; } follow.x = bots[0].u;
    if (fly.on) { fly.t = Math.min(1, fly.t + dt / 1.1); const e = ease(fly.t); cam.position.lerpVectors(fly.p0, fly.p1, e); orbit.target.lerpVectors(fly.q0, fly.q1, e); if (fly.t >= 1) fly.on = false; }
    orbit.update(); const night = getComputedStyle(document.body).color.startsWith('rgb(24'); if (night !== dark) { dark = night; gl.toneMappingExposure = 1; sun.intensity = night ? .56 : .66; }
    gl.render(scene, cam); drawLabels();
  }
  const loop = t => { const dt = Math.min(.05, (t - last) / 1000); last = t; if (seen && !document.hidden) frame(dt); requestAnimationFrame(loop); };

  // start: the robot is already half way through closing, so the first picture shows it at work
  cam.aspect = stage.clientWidth / stage.clientHeight; bots.forEach(b => { b.u = mix(OPEN, SHUT, .45); b.goal = SHUT; b.c.update(b.u); }); follow.x = bots[0].u; if (calm) go(bots[0].u);
  if (saved?.d) { S.d = saved.d; $('rod').value = S.d; } if (saved?.time) S.time = saved.time;
  setPlay(S.play); setMode(location.hash.slice(1) || saved?.mode || 'window', true); $('wait').remove(); requestAnimationFrame(loop);
  window.claude?.hot?.snapshot?.(() => ({ mode: S.mode, d: S.d, time: S.time }));
  window.curtain = { S, A, bots, setMode, frame, showTime, cam, orbit }; // for checks from the browser console
}
const boot = saved => load().then(m => start(m, saved)).catch(e => { console.error(e); const w = $('wait'); if (w) w.textContent = `${e.message || 'The 3D view could not start.'} Reload the page to try again. The text below works without it.`; });
window.claude?.hot?.ready ? window.claude.hot.ready(boot) : boot(window.claude?.hot?.data);
}
