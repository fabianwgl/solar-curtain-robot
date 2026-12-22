// The robot as a three.js object. Units: mm. Axes as in the CAD file: X along the rod, Y across (- = window, + = room), Z up.
// makeRobot(meshes) returns { root, nodes, setRod(d), setSpin(x), hang(y, end), plugNear(), pose() }.
const FIT = (() => {
  // same maths as cad/curtain_robot.py
  const C = 1.5, RT = 10, HALF = 6, ALPHA = 25 * Math.PI / 180, RW = 5, ZPIN = -3;
  const rodZ = d => RT + Math.sqrt((d / 2 + C) ** 2 - HALF ** 2);
  const axle = d => RW + d / 2 / Math.cos(ALPHA);
  const pick = (d, holes) => {
    let best = null;
    for (const h of holes) {
      const rz = h + ZPIN - rodZ(d) - axle(d);
      if (rz >= -5.5 && rz <= 3 && (!best || Math.abs(rz + 1.5) < Math.abs(best.rz + 1.5))) best = { hole: h, rz };
    }
    return best;
  };
  return d => {
    const l = pick(d, [45, 50, 55, 60]), b = l || pick(d, [30, 35, 40, 45]);
    const R = Math.hypot(32, 4), phi = Math.atan2(4, 32);
    const zRod = b.rz + rodZ(d);
    return { yoke: l ? 'L' : 'S', hole: b.hole, rz: b.rz, zRod, zAxle: zRod + axle(d), angle: Math.asin((b.rz + 4) / R) - phi, idlerR: axle(d) - d / 2 * Math.cos(ALPHA) };
  };
})();

function makeRobot(meshes) {
  const T = THREE, nodes = {}, root = new T.Group(), flip = new T.Group(), frame = new T.Group();
  root.add(flip); flip.add(frame);
  flip.position.z = -16; frame.position.z = 16;

  const std = (color, o = {}) => new T.MeshStandardMaterial({ color, roughness: .62, metalness: 0, envMapIntensity: o.metalness ? 1 : .5, ...o });
  const M = makeRobot.mats ||= {
    shell: std(0xe4e3dd), cover: std(0xcfd2d3), hot: std(0xff7a1a, { roughness: .5 }), steel: std(0xbfc5cb, { metalness: .85, roughness: .32 }),
    brass: std(0xd2ab58, { metalness: .8, roughness: .35 }), rubber: std(0x17191c, { roughness: .95 }), pcb: std(0x0f6b46, { roughness: .5 }),
    black: std(0x1b1d20), red: std(0xc4302b, { roughness: .5 }), white: std(0xfafafa), cable: std(0x8f989f, { roughness: .7 }), cell: std(0x1f84d6, { roughness: .38 }), mark: std(0xffffff, { roughness: .9 }),
    edge: new T.LineBasicMaterial({ color: 0x2b3a46, transparent: true, opacity: .42 }), shellEdge: new T.LineBasicMaterial({ color: 0x2b3a46, transparent: true, opacity: .42 }),
    cut: new T.MeshBasicMaterial({ color: 0x1a6fb3, side: T.BackSide }),
  };
  const cache = makeRobot.cache ||= {};
  const geo = (key, make) => cache[key] ||= make();

  const solid = (g, mat) => { const m = new T.Mesh(g, mat); m.castShadow = m.receiveShadow = true; return m; };
  const box = (x0, x1, y0, y1, z0, z1, mat) => { const m = solid(geo(`b${[x1 - x0, y1 - y0, z1 - z0].map(v => v.toFixed(2))}`, () => new T.BoxGeometry(x1 - x0, y1 - y0, z1 - z0)), mat); m.position.set((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2); return m; };
  const rodY = (r, y0, y1, mat, x = 0, z = 0) => { const m = solid(geo(`c${r},${(y1 - y0).toFixed(2)}`, () => new T.CylinderGeometry(r, r, y1 - y0, 28)), mat); m.position.set(x, (y0 + y1) / 2, z); return m; };
  const cad = (name, mat, shell) => {
    const g = geo(name, () => {
      const p = meshes[name], b = new T.BufferGeometry();
      b.setAttribute('position', new T.BufferAttribute(Float32Array.from(p.v, v => v / 100), 3));
      b.setIndex(p.t); b.computeVertexNormals(); return b;
    });
    const m = solid(g, mat);
    m.add(new T.LineSegments(geo(name + ':e', () => new T.EdgesGeometry(g, 32)), shell ? M.shellEdge : M.edge));
    if (shell) { const c = new T.Mesh(g, M.cut); c.name = 'cut'; c.visible = false; m.add(c); }
    return m;
  };
  // a movable unit; `ex` is where it goes when the robot is pulled apart
  const node = (name, parent, home, ex, ...kids) => {
    const g = new T.Group(); g.name = name; g.userData = { home: new T.Vector3(...home), off: new T.Vector3(), ex: new T.Vector3(...ex) };
    if (kids.length) g.add(...kids); parent.add(g); nodes[name] = g; return g;
  };
  const screw = (len, dir) => {
    const s = new T.Group(), turn = new T.Group(); turn.name = 'turn';
    const shaft = rodY(1.5, -len, 0, M.steel), head = rodY(2.8, 0, 2, M.steel), slot = box(-1.7, 1.7, 1.55, 2.06, -.35, .35, M.black), slot2 = box(-.35, .35, 1.55, 2.06, -1.7, 1.7, M.black);
    turn.add(shaft, head, slot, slot2); s.add(turn);
    s.quaternion.setFromUnitVectors(new T.Vector3(0, 1, 0), new T.Vector3(...dir)); return s;
  };
  const bearing = () => {
    const g = new T.Group(), ring = (a, b, h) => new T.LatheGeometry([[a, -h], [b, -h], [b, h], [a, h], [a, -h]].map(p => new T.Vector2(...p)), 36);
    g.add(solid(geo('br1', () => ring(4.1, 5, 2)), M.steel), solid(geo('br2', () => ring(1.5, 2.5, 2)), M.steel), solid(geo('br3', () => ring(2.5, 4.1, 1.8)), M.cover)); return g;
  };

  // body and everything fixed to it
  node('body', frame, [0, 0, 0], [0, 0, 0], cad('body', M.shell, true));

  // drive unit on the swing arm: pivot at x -32, z -4
  const unit = node('arm', frame, [0, 0, 0], [0, 0, -88]);
  const pivot = new T.Group(), arm = new T.Group(); pivot.position.set(-32, 0, -4); arm.position.set(32, 0, 4); pivot.add(arm); unit.add(pivot);
  arm.add(cad('arm', M.hot));
  const rollerNode = node('roller', arm, [0, 0, 0], [0, 0, 0]), spin = new T.Group(); rollerNode.add(spin);
  spin.add(cad('roller', M.hot), box(-5.5, 5.5, 9.42, 9.6, -.7, .7, M.mark), box(-5.5, 5.5, -9.6, -9.42, -.7, .7, M.mark));
  const torus = geo('oring', () => new T.TorusGeometry(10, 1.5, 18, 56).rotateX(Math.PI / 2));
  [[1, 6], [2, -6]].forEach(([i, y]) => {
    const m = solid(torus, M.rubber), dots = [0, 1, 2, 3].map(k => { const a = k * Math.PI / 2, b = box(-.6, .6, -.9, .9, -.2, .2, M.mark); b.position.set(Math.sin(a) * 11.42, 0, Math.cos(a) * 11.42); b.rotation.y = a; return b; });
    node('oring' + i, spin, [0, y, 0], [0, Math.sign(y) * 13, 0], m, ...dots);
  });
  node('rollerBearing', arm, [0, -13, 0], [0, -26, 0], bearing());
  node('rollerScrew', arm, [0, -15, 0], [0, -40, 0], screw(12, [0, -1, 0]));
  const can = geo('can', () => {
    const s = new T.Shape(), a = Math.acos(5 / 6); s.absarc(0, 0, 6, a, Math.PI - a); s.absarc(0, 0, 6, Math.PI + a, -a + 2 * Math.PI); s.closePath();
    return new T.ExtrudeGeometry(s, { depth: 15, bevelEnabled: false, curveSegments: 20 }).rotateX(Math.PI / 2).translate(0, 15, 0);
  });
  const canMesh = solid(can, M.steel); canMesh.position.y = 21.5;
  node('motor', arm, [0, 0, 0], [0, 60, 0],
    box(-5, 5, 12.5, 14, -6, 6, M.brass), box(-4.6, 4.6, 14, 20, -5.6, 5.6, M.brass), box(-5, 5, 20, 21.5, -6, 6, M.brass), canMesh,
    rodY(1.5, 2.5, 12.5, M.steel), rodY(2, 11.8, 12.5, M.brass), box(-5, 5, 36.5, 37.3, -6.8, 6.8, M.pcb), rodY(3.6, 37.3, 43, M.black), box(5, 9, 37.3, 43, -4, 4, M.white));
  const tie = [box(-8.7, -7.7, 26.6, 28.9, -8.4, 7.2, M.black), box(7.7, 8.7, 26.6, 28.9, -8.4, 7.2, M.black), box(-8.7, 8.7, 26.6, 28.9, 6.2, 7.2, M.black), box(-8.7, 8.7, 26.6, 28.9, -8.4, -7.4, M.black)];
  node('tie', arm, [0, 0, 0], [0, 26, 30], ...tie);

  // electronics
  node('power', frame, [39.5, -12, 1], [92, -14, -60], box(-12.5, 12.5, -10, 10, -2.6, -1, M.pcb), box(-10.3, -5.7, -6, 0, -8.2, -2.6, M.black),
    box(-1, 10.7, -6.5, 2.1, -4.2, -2.6, M.red), box(3.3, 6.3, -3.1, -1.5, -5.4, -4.2, M.black), box(-9.5, -6.5, 4, 6.4, -5.6, -2.6, M.hot), box(-2, 1, 5, 7.4, -5.6, -2.6, M.hot));
  node('xiao', frame, [40, 19.3, -23.3], [104, 14, -30], box(0, 1.2, -8.9, 8.9, -10.5, 10.5, M.pcb), box(1.2, 4.4, -4.5, 4.5, -10.6, -3.3, M.steel), box(1.2, 3, -6, 6, -2, 9.5, M.steel));
  node('driver', frame, [28.35, 23.08, 0], [84, 34, -44], box(-6.35, 6.35, -5.08, 5.08, -1, .6, M.pcb), box(-1.5, 1.5, -1.5, 1.5, -2, -1, M.black));

  // battery cable: a short piece while the robot is built, the real length on a curtain
  const tube = (pts, n) => new T.TubeGeometry(new T.CatmullRomCurve3(pts.map(p => new T.Vector3(...p)), false, 'centripetal'), n, 1.9, 14);
  // USB-C, Z up, plug and socket meet at z = 0: the mouth of the socket
  const usb = (w, t, z0, z1, hole) => {
    const oval = (P, w, t) => { const p = new P(), a = (w - t) / 2; p.absarc(a, 0, t / 2, -Math.PI / 2, Math.PI / 2); p.absarc(-a, 0, t / 2, Math.PI / 2, 1.5 * Math.PI); p.closePath(); return p; };
    return geo(`usb${[w, t, z1 - z0, !!hole]}`, () => { const s = oval(T.Shape, w, t); if (hole) s.holes.push(oval(T.Path, ...hole)); return new T.ExtrudeGeometry(s, { depth: z1 - z0, bevelEnabled: false, curveSegments: 16 }); });
  };
  const usbPart = (mat, w, t, z0, z1, hole) => { const m = solid(usb(w, t, z0, z1, hole), mat); m.position.z = z0; return m; };
  const usbPlug = () => [usbPart(M.black, 12.2, 6.4, 0, 18), usbPart(M.black, 7.6, 5.8, 18, 25), usbPart(M.steel, 8.25, 2.4, -6.6, 0, [7.5, 1.7])];
  // a board with a USB-C socket, as in the CAD file: the board lies at -Y, its front edge `mouth` below the mouth of the socket
  const usbBoard = (w, len, mouth) => [box(-w / 2, w / 2, -3.23, -1.63, -mouth - len, -mouth, M.pcb), usbPart(M.steel, 8.94, 3.26, -7.35, 0, [8.34, 2.66]), box(-4, 4, -1.2, 1.2, -7.35, -6.7, M.black), box(-3.3, 3.3, -.35, .35, -6.7, -1.2, M.white)];
  // the socket sits behind an opening in the room-side wall. The plug goes straight in above the hem and the cable hangs down from it
  const MOUTH = 46.6, UX = 40, UZ = -6, TOP = [[UX, MOUTH + 20, UZ], [UX, MOUTH + 26, UZ - .3], [UX, MOUTH + 34, UZ - 4.5], [UX, MOUTH + 37.5, UZ - 15]];
  const turned = (a, ...kids) => { const g = new T.Group(); g.rotation.x = a; g.add(...kids); return g; };
  node('usb', frame, [UX, MOUTH, UZ], [0, 34, 0], turned(-Math.PI / 2, ...usbBoard(20.32, 13.97, 0)));
  node('plug4', frame, [UX, MOUTH, UZ], [0, 66, 0], turned(-Math.PI / 2, ...usbPlug()));
  // height of the box's socket above the lower end of the box; the cable ends 10 mm inside the plug
  const SOCKET = 108.42, END = [45, 87, -64], shortCable = solid(geo('cable', () => tube([...TOP, [44, 88, -34], [45, 87, -54]], 60)), M.cable);
  const longCable = new T.Group(); longCable.visible = false;
  node('cable', frame, [0, 0, 0], [0, 66, 0], shortCable, longCable);
  node('plug1', frame, END, [0, 66, 0], ...usbPlug());

  // battery box, in its own frame as in the CAD file: Z up, origin on the cell's axis at the outer floor, -Y = the curtain
  const upright = (r, z0, z1, mat, x = 0, y = 0) => { const m = solid(geo(`z${r},${(z1 - z0).toFixed(2)}`, () => new T.CylinderGeometry(r, r, z1 - z0, 40).rotateX(Math.PI / 2)), mat); m.position.set(x, y, (z0 + z1) / 2); return m; };
  const NEAR = [END[0], END[1], END[2] - SOCKET], pod = node('pod', root, NEAR, [-285, -97, 44]), ntc = new T.Group();
  node('box', pod, [0, 0, 0], [0, 0, 0], cad('battery_box', M.shell));
  node('cell', pod, [0, 0, 2.5], [0, 0, 80], upright(9.2, 0, 69, M.cell), upright(8.2, -.25, 69.25, M.steel), upright(9.26, 56, 63, M.white));
  ntc.rotation.z = Math.PI; ntc.add(box(9, 11.6, -1.6, 1.6, 40, 45, M.black));
  node('ntc', pod, [0, 0, 0], [-14, 0, 80], ntc);
  node('fuse', pod, [12, 0, 0], [14, 0, 80], upright(1.4, 52, 59.1, M.pcb), upright(.4, 46, 65, M.steel));
  node('switch', pod, [10.4, 0, 30], [14, 0, 80], box(0, 1.6, -4.32, 4.32, 0, 11.7, M.red), box(1.6, 2.7, -.8, .8, 4.4, 7.3, M.black));
  const jst = x => [box(x - 4, x + 4, -1.63, 3.97, -24.72, -17.22, M.white), box(x - 2.8, x + 2.8, -.6, 2.9, -24.9, -24.72, M.black)];
  const board = usbBoard(31.75, 25.4, 1.02); for (const m of board) m.position.z += 1.02;
  node('charger', pod, [0, 0, SOCKET - 1.02], [0, 0, 78], ...board, ...jst(-4.45), ...jst(4.45), box(-1.6, 1.6, -1.63, -.7, -14, -10.8, M.black), box(5, 7.6, -1.63, 0, -13, -10.4, M.black));
  node('cap', pod, [0, 0, 107.6], [0, 0, 90], cad('battery_cap', M.cover));
  [-1, 1].forEach((s, i) => node('capScrew' + (i + 1), pod, [s * 15.2, -s * 8.4, 110.6], [0, 0, 106], screw(12, [0, 0, 1])));
  [8, 84].forEach((z, i) => node('clip' + (i + 1), pod, [0, -16.5, z], [0, -24, 0], cad('cable_clip', M.hot)));

  // cover with the spring preload
  const cov = node('cover', frame, [0, 0, 0], [0, 0, -158], cad('cover', M.cover, true));
  const helix = geo('helix', () => {
    class Coil extends T.Curve { getPoint(t) { const n = 6.5, a = t * n * 2 * Math.PI; return new T.Vector3(4 * Math.cos(a), 4 * Math.sin(a), t); } }
    return new T.TubeGeometry(new Coil(), 220, .5, 8);
  });
  const springs = [];
  [[1, 5], [2, -5]].forEach(([i, y]) => {
    node('cup' + i, cov, [-18, y, -28.1], [0, 0, 26], cad('cup', M.hot));
    const s = solid(helix, M.steel); springs.push(s);
    node('spring' + i, cov, [-18, y, -22.1], [0, 0, 42], s);
    node('preload' + i, cov, [-18, y, -36], [0, 0, -26], screw(16, [0, 0, -1]));
  });
  [[-22, -27.7], [22, -27.7], [-55, 43.6], [55, 43.6], [-73.5, 0], [73.5, 0]].forEach(([x, y], i) => node('coverScrew' + (i + 1), frame, [x, y, -36], [0, 0, -188], screw(12, [0, 0, -1])));

  // solar panel
  const pf = node('frame', frame, [0, 0, 0], [0, -62, 0], cad('panel_frame', M.cover, true));
  const tex = geo('ptex', () => {
    const c = document.createElement('canvas'); c.width = 880; c.height = 480; const x = c.getContext('2d');
    x.fillStyle = '#0d1b52'; x.fillRect(0, 0, 880, 480);
    for (let i = 0; i < 12; i++) { x.fillStyle = i % 2 ? '#132469' : '#10205e'; x.fillRect(20 + i * 70, 22, 66, 436); }
    x.strokeStyle = '#c9d4e6'; x.lineWidth = 1; for (let y = 40; y < 450; y += 14) { x.globalAlpha = .4; x.beginPath(); x.moveTo(20, y); x.lineTo(860, y); x.stroke(); }
    x.globalAlpha = 1; x.lineWidth = 5; for (const y of [150, 330]) { x.beginPath(); x.moveTo(20, y); x.lineTo(860, y); x.stroke(); }
    const t = new T.CanvasTexture(c); t.encoding = T.sRGBEncoding; t.anisotropy = 8; return t;
  });
  const face = solid(geo('pface', () => new T.PlaneGeometry(110, 60).rotateX(Math.PI / 2)), M.panel ||= new T.MeshStandardMaterial({ map: tex, roughness: .2, metalness: .2, envMapIntensity: .6 }));
  face.position.set(0, -42.36, -30.3);
  node('panel', pf, [0, 0, 0], [0, -44, 0], box(-55, 55, -42.3, -39.3, -60.3, -.3, M.black), face);
  [-1, 1].forEach((s, i) => node('panelScrew' + (i + 1), frame, [s * 62.6, -39.3, -22], [0, -136, 0], screw(12, [0, -1, 0])));

  // yokes with idlers
  const yokes = [-1, 1].map((s, i) => {
    const n = i + 1, y = node('yoke' + n, frame, [s * 70.8, 0, 40], [0, 0, 92]);
    const L = cad('yoke_L', M.shell, true), S = cad('yoke_S', M.shell, true); y.add(L, S);
    const sp = node('spool' + n, y, [0, 0, 0], [0, 0, -46]), turn = new T.Group(); sp.add(turn);
    turn.add(cad('spool', M.hot), box(-12.5, -6, 19.7, 19.9, -.8, .8, M.mark), box(-12.5, -6, -19.9, -19.7, -.8, .8, M.mark));
    node('idlerBearingA' + n, sp, [0, 17.6, 0], [0, 16, 0], bearing()); node('idlerBearingB' + n, sp, [0, -17.6, 0], [0, -16, 0], bearing());
    node('axle' + n, y, [0, 0, 0], [0, 0, -78], rodY(1.5, -34, 34, M.steel));
    const nut = () => solid(geo('nut', () => new T.CylinderGeometry(3.17, 3.17, 2.4, 6)), M.steel);
    node('nutA' + n, y, [0, 31.7, 0], [0, 16, 0], nut()); node('nutB' + n, y, [0, -31.7, 0], [0, -16, 0], nut());
    return { y, L, S, turn };
  });
  let k = 0;
  for (const sx of [-1, 1]) for (const sy of [-1, 1]) node('pin' + ++k, frame, [sx * 80, sy * 26.5, -3], [sx * 42, 0, 0], screw(20, [sx, 0, 0]));

  const shells = []; root.traverse(o => o.name === 'cut' && shells.push(o));
  const R = {
    root, nodes, flip, M, shells, fit: null, shown: null,
    setRod(d, smooth = 1) {
      const f = R.fit = FIT(d), s = R.shown ||= { ...f };
      for (const key of ['zRod', 'zAxle', 'angle', 'rz']) s[key] += (f[key] - s[key]) * smooth;
      root.position.z = -s.zRod; pivot.rotation.y = -s.angle;
      for (const y of yokes) { y.y.userData.home.z = s.zAxle; y.L.visible = f.yoke === 'L'; y.S.visible = f.yoke === 'S'; }
    },
    // battery box on a curtain. y(z): where the fabric is, end: lower end of the box, both seen from the rod's axis. The cable goes over the hem and down
    hang(y, end) {
      const z = R.fit.zRod, tilt = -Math.asin((y(end + 90) - y(end + 8)) / 82), x = 30, on = h => [x, y(h) + 2.1, h + z];
      const foot = y(end + 50) + 18.6 + 50 * Math.sin(tilt), at = h => [x, foot - h * Math.sin(tilt), end + z + h * Math.cos(tilt)], top = end + SOCKET + 10; // at: on the axis of the box
      const pts = [...TOP, [38, 85, -46], ...Array.from({ length: 20 }, (_, i) => -110 - 60 * i).filter(h => h > top + 90).map(on), on(top + 64), at(SOCKET + 34), at(SOCKET + 10)];
      longCable.clear(); const line = tube(pts, 260); R.cable = line.parameters.path.getLength() + 30; longCable.add(solid(line, M.cable)); longCable.visible = true; shortCable.visible = false; // R.cable: from mouth to mouth
      for (let h = -108; h > top + 60; h -= 150) { const c = cad('cable_clip', M.hot); c.position.set(...on(h)); longCable.add(c); }
      nodes.plug1.userData.home.set(...at(SOCKET)); pod.userData.home.set(...at(0)); pod.rotation.x = nodes.plug1.rotation.x = tilt;
    },
    plugNear() { longCable.visible = false; shortCable.visible = true; nodes.plug1.userData.home.set(...END); pod.userData.home.set(...NEAR); pod.rotation.x = nodes.plug1.rotation.x = 0; },
    setSpin(x) { spin.rotation.y = -x / 11.35; for (const y of yokes) y.turn.rotation.y = x / R.fit.idlerR; },
    pose() {
      for (const n in nodes) {
        const g = nodes[n], u = g.userData; g.position.copy(u.home).add(u.off);
        const t = g.children[0]?.children?.[0]; if (t?.name === 'turn') t.rotation.y = u.off.length() * .9;
      }
      // springs: between the cup and the arm, never longer than their free length
      const gap = 17.6 + R.shown.rz * 14 / 32 - cov.userData.off.z + unit.userData.off.z;
      springs.forEach((s, i) => { const free = Math.min(25, Math.max(9, gap - nodes['spring' + (i + 1)].userData.off.z)); s.scale.z = free; });
    },
    rest() { for (const n in nodes) { nodes[n].userData.off.set(0, 0, 0); nodes[n].visible = true; } flip.rotation.x = 0; },
  };
  R.setRod(25); R.pose(); return R;
}
