/* Landing C3 behaviour: reveal on scroll and the level flow, a pipeline that follows one articulated bus from a cabin camera frame to a level word.
   One crowd list feeds every view (camera, detector, floor map, level, bus stop screen, phone), so the numbers always agree.
   Capacities, seats and hand grips are the real articulated bus (AB) numbers from data/levels.json and data/registry.json. */
(function () {
  var doc = document.documentElement;
  doc.classList.add('js');
  var params = new URLSearchParams(location.search);
  if (params.has('static')) doc.classList.add('static');
  var still = params.has('static') || window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* ---------- reveal ---------- */
  var els = [].slice.call(document.querySelectorAll('.reveal'));
  if (params.has('static') || !('IntersectionObserver' in window)) {
    els.forEach(function (e) { e.classList.add('shown'); });
  } else {
    var io = new IntersectionObserver(function (list) {
      list.forEach(function (en) { if (en.isIntersecting) { en.target.classList.add('shown'); io.unobserve(en.target); } });
    }, { threshold: 0.12, rootMargin: '0px 0px -6% 0px' });
    els.forEach(function (e) { io.observe(e); });
  }
  requestAnimationFrame(function () { els.forEach(function (e) { if (e.getBoundingClientRect().top < innerHeight) e.classList.add('shown'); }); });

  var root = document.getElementById('flow');
  if (!root) return;

  /* ---------- the bus and its numbers ---------- */
  var BUS = { joint: [9.0, 10.6], doors: [[3.19, 4.43], [7.36, 8.6], [11.35, 12.59], [15.61, 16.85]], womenTo: 8.0, cams: [1.45, 10.06] };
  var AB = { seats: 40, hg: 75, cap: 115, women: { seats: 16.7, hg: 30.82, cap: 47.52 }, mixed: { seats: 23.3, hg: 44.18, cap: 67.48 } };
  var STATES = [
    { name: 'Seats', cls: 's', w: 9, m: 15 },
    { name: 'Standing', cls: 't', w: 26, m: 36 },
    { name: 'Crowded', cls: 'c', w: 44, m: 56 },
    { name: 'Full', cls: 'f', w: 52, m: 68 }
  ];
  var FG = ['var(--chip-seats-fg)', 'var(--chip-standing-fg)', 'var(--chip-crowded-fg)', 'var(--chip-full-fg)'];
  var CLS = ['s', 't', 'c', 'f'];
  function levelOf(n, a) { var f = n / a.cap; if (f < a.seats / a.cap) return 0; if (f < (a.seats + a.hg / 2) / a.cap) return 1; if (f < 1) return 2; return 3; }

  /* ---------- the crowd ---------- */
  var seed = 7;
  function rnd() { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; }
  function shuffle(a) { for (var i = a.length - 1; i > 0; i--) { var j = Math.floor(rnd() * (i + 1)); var t = a[i]; a[i] = a[j]; a[j] = t; } return a; }
  function nearDoor(x, pad) { return BUS.doors.some(function (d) { return x > d[0] - pad && x < d[1] + pad; }); }
  function pick(list, n) { if (list.length <= n) return list; var r = []; for (var i = 0; i < n; i++) r.push(list[Math.round(i * (list.length - 1) / (n - 1))]); return r; }
  function cands(x0, x1) {
    var o = [];
    for (var x = x0; x <= x1 + 1e-6; x += 0.42) {
      if (x > BUS.joint[0] - 0.25 && x < BUS.joint[1] + 0.25) continue;
      o.push({ x: x, y: -1 });
      if (!nearDoor(x, 0.32)) o.push({ x: x, y: 1 });
    }
    return o;
  }
  function dress(p) {
    p.sh = Math.floor(rnd() * 4);
    return p;
  }
  var wSeats = shuffle(pick(cands(1.9, 7.9), 17)).map(function (s) { return dress({ x: s.x, y: s.y, seat: true }); });
  var mSeats = shuffle(pick(cands(8.3, 17.3), 23)).map(function (s) { return dress({ x: s.x, y: s.y, seat: true }); });
  var slots = [];
  for (var sx = 1.8; sx <= 17.35; sx += 0.5) {
    [-0.42, 0, 0.42].forEach(function (sy, k) {
      var x = sx + (k === 1 ? 0.25 : 0) + (rnd() - 0.5) * 0.12;
      slots.push(dress({ x: x, y: sy + (rnd() - 0.5) * 0.1, seat: false }));
    });
  }
  var wSlots = shuffle(slots.filter(function (p) { return p.x < BUS.womenTo; }));
  var mSlots = shuffle(slots.filter(function (p) { return p.x >= BUS.womenTo; }));
  function take(seats, sl, n) { var o = []; for (var i = 0; i < n; i++) o.push(i < seats.length ? seats[i] : sl[i - seats.length]); return o; }
  function crowd(st) { return take(wSeats, wSlots, st.w).concat(take(mSeats, mSlots, st.m)); }

  /* ---------- camera projection (a ceiling camera at the front of the bus, looking back and down) ---------- */
  var CAM = { x: 1.0, z: 2.3, p: 21 * Math.PI / 180, f: 275, W: 480, H: 300 };
  var cp = Math.cos(CAM.p), sp = Math.sin(CAM.p);
  function prj(x, y, z) {
    var vx = x - CAM.x, vz = z - CAM.z, d = vx * cp - vz * sp, yc = vx * sp + vz * cp;
    if (d < 0.3) return null;
    var k = CAM.f / d;
    return { x: CAM.W / 2 + y * k, y: CAM.H / 2 - yc * k, d: d, k: k };
  }
  function Q(pts, fill, extra) {
    var o = [];
    for (var i = 0; i < pts.length; i++) { var q = prj(pts[i][0], pts[i][1], pts[i][2]); if (!q) return ''; o.push(q.x.toFixed(1) + ',' + q.y.toFixed(1)); }
    return '<polygon points="' + o.join(' ') + '" fill="' + fill + '"' + (extra ? ' ' + extra : '') + '/>';
  }
  function rect(x, y, w, h, fill, rx) { return '<rect x="' + x.toFixed(1) + '" y="' + y.toFixed(1) + '" width="' + Math.max(w, 0).toFixed(1) + '" height="' + Math.max(h, 0).toFixed(1) + '" rx="' + (rx || 0).toFixed(1) + '" fill="' + fill + '"/>'; }

  var X0 = 2.0, X1 = 9.1, YEL = '#f2b705';
  function cabinBG() {
    var s = '<defs><linearGradient id="cabfloor" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#7b93b8"/><stop offset="1" stop-color="#46618f"/></linearGradient></defs><rect width="480" height="300" fill="#dde4ee"/>', x;
    s += Q([[X0, -1.25, 2.5], [X1, -1.25, 2.5], [X1, 1.25, 2.5], [X0, 1.25, 2.5]], '#e8edf4');
    s += Q([[X0, -0.17, 2.5], [X1, -0.17, 2.5], [X1, 0.17, 2.5], [X0, 0.17, 2.5]], '#fbfdff');
    for (x = 3.2; x < X1; x += 1.6) s += Q([[x, -0.17, 2.5], [x + 0.04, -0.17, 2.5], [x + 0.04, 0.17, 2.5], [x, 0.17, 2.5]], '#cfd8e6');
    [-1, 1].forEach(function (sd) {
      var yw = sd * 1.25;
      s += Q([[X0, yw, 1.95], [X1, yw, 1.95], [X1, yw, 2.5], [X0, yw, 2.5]], '#cdd5e1');
      s += Q([[X0, yw, 0], [X1, yw, 0], [X1, yw, 0.95], [X0, yw, 0.95]], '#aab6c8');
      for (x = X0; x < X1; x += 1.5) {
        var a = x + 0.06, b = Math.min(x + 1.44, X1);
        if (sd > 0 && BUS.doors.some(function (d) { return b > d[0] && a < d[1]; })) continue;
        s += Q([[a, yw, 0.95], [b, yw, 0.95], [b, yw, 1.95], [a, yw, 1.95]], '#a9cdea');
        s += Q([[a, yw, 1.55], [b, yw, 1.55], [b, yw, 1.95], [a, yw, 1.95]], '#bfdaf0');
      }
      s += Q([[X0, yw, 0.93], [X1, yw, 0.93], [X1, yw, 0.97], [X0, yw, 0.97]], '#8b97ab');
    });
    BUS.doors.forEach(function (d) {
      if (d[0] > X1 || d[1] < X0) return;
      var a = Math.max(d[0], X0), b = Math.min(d[1], X1), m = (a + b) / 2;
      s += Q([[a, 1.25, 0.05], [b, 1.25, 0.05], [b, 1.25, 2.1], [a, 1.25, 2.1]], '#c3def3', 'stroke="#2c384d" stroke-width="1.6"');
      s += Q([[m - 0.02, 1.25, 0.05], [m + 0.02, 1.25, 0.05], [m + 0.02, 1.25, 2.1], [m - 0.02, 1.25, 2.1]], '#2c384d');
      s += Q([[a, 1.25, 1.0], [b, 1.25, 1.0], [b, 1.25, 1.06], [a, 1.25, 1.06]], '#f7fbff', 'opacity=".7"');
    });
    s += Q([[X0, -1.25, 0], [X1, -1.25, 0], [X1, 1.25, 0], [X0, 1.25, 0]], 'url(#cabfloor)');
    BUS.doors.forEach(function (d) {
      if (d[0] > X1 || d[1] < X0) return;
      var a = Math.max(d[0], X0), b = Math.min(d[1], X1);
      s += Q([[a, 0.72, 0], [b, 0.72, 0], [b, 0.8, 0], [a, 0.8, 0]], YEL);
    });
    s += Q([[BUS.womenTo, -1.25, 0], [BUS.womenTo + 0.07, -1.25, 0], [BUS.womenTo + 0.07, 1.25, 0], [BUS.womenTo, 1.25, 0]], '#e58bb4');
    /* the bellows to the rear carriage: a pleated tunnel */
    s += Q([[X1, -1.25, 0], [X1, 1.25, 0], [X1, 1.25, 2.5], [X1, -1.25, 2.5]], '#d3dae6');
    var T = 1.3, N = 9;
    for (var j = 0; j < N; j++) {
      var ta = j / N, tb = (j + 1) / N, xa = X1 + ta * T, xb = X1 + tb * T;
      var ha = 0.86 - 0.12 * ta, hb = 0.86 - 0.12 * tb, za = 0.05 + 0.1 * ta, zb = 0.05 + 0.1 * tb, ya = 2.08 - 0.18 * ta, yb = 2.08 - 0.18 * tb;
      var c1 = j % 2 ? '#2b3242' : '#444d62';
      s += Q([[xa, -ha, za], [xb, -hb, zb], [xb, -hb, yb], [xa, -ha, ya]], c1);
      s += Q([[xa, ha, za], [xb, hb, zb], [xb, hb, yb], [xa, ha, ya]], c1);
      s += Q([[xa, -ha, ya], [xb, -hb, yb], [xb, hb, yb], [xa, ha, ya]], j % 2 ? '#3a4256' : '#505a70');
      s += Q([[xa, -ha, za], [xb, -hb, zb], [xb, hb, zb], [xa, ha, za]], j % 2 ? '#5b6a86' : '#6b7a95');
    }
    s += Q([[X1 + T, -0.74, 0.15], [X1 + T, 0.74, 0.15], [X1 + T, 0.74, 1.9], [X1 + T, -0.74, 1.9]], '#b4c6df');
    [-0.55, 0.55].forEach(function (y) {
      s += Q([[X0, y - 0.03, 2.12], [X1, y - 0.03, 2.12], [X1, y + 0.03, 2.12], [X0, y + 0.03, 2.12]], YEL);
      for (x = 2.7; x < X1 - 0.2; x += 0.85) {
        var g = prj(x, y, 1.98), h = prj(x, y, 2.12);
        if (g && h) s += '<line x1="' + h.x.toFixed(1) + '" y1="' + h.y.toFixed(1) + '" x2="' + g.x.toFixed(1) + '" y2="' + g.y.toFixed(1) + '" stroke="#8793a8" stroke-width="' + (0.02 * g.k).toFixed(1) + '"/><ellipse cx="' + g.x.toFixed(1) + '" cy="' + (g.y + 0.06 * g.k).toFixed(1) + '" rx="' + (0.055 * g.k).toFixed(1) + '" ry="' + (0.075 * g.k).toFixed(1) + '" fill="none" stroke="#7b879c" stroke-width="' + (0.025 * g.k).toFixed(1) + '"/>';
      }
    });
    return s;
  }
  var CABIN = cabinBG().replace('url(#cabfloor)', 'url(#cabfloor)');
  var POLES = [[3.0, 0.72], [4.62, 0.72], [7.2, 0.72], [8.7, 0.72], [3.4, -0.72], [5.4, -0.72], [7.4, -0.72], [8.7, -0.72]];
  function poleSVG(x, y) { return Q([[x - 0.028, y, 0], [x + 0.028, y, 0], [x + 0.028, y, 2.12], [x - 0.028, y, 2.12]], YEL); }
  function seatSVG(st) {
    var sd = st.y < 0 ? -1 : 1, yw = sd * 1.25, yi = sd * 0.72, a = st.x - 0.21, b = st.x + 0.21, red = st.x < 3.2;
    var back = red ? '#c24848' : '#3866b8', top = red ? '#dd6464' : '#4d82dc', face = red ? '#b83f3f' : '#2f58a2';
    return Q([[a, yw, 0], [b, yw, 0], [b, yi, 0], [a, yi, 0]], 'rgba(20,30,50,.16)') +
      Q([[a + 0.04, yi - sd * 0.06, 0.02], [b - 0.04, yi - sd * 0.06, 0.02], [b - 0.04, yi - sd * 0.06, 0.3], [a + 0.04, yi - sd * 0.06, 0.3]], '#2a3345') +
      Q([[a, yw, 0.45], [b, yw, 0.45], [b, yw, 1.05], [a, yw, 1.05]], back) +
      Q([[a, yi, 0.28], [b, yi, 0.28], [b, yi, 0.45], [a, yi, 0.45]], face) +
      Q([[a, yw, 0.45], [b, yw, 0.45], [b, yi, 0.45], [a, yi, 0.45]], top);
  }
  /* the common avatar silhouette: round head, short neck, sloping shoulders, one path, one colour family.
     Unit box 100 wide, head centre at (50,36), shoulders end at y=100. The body is stretched down to the seat or floor. */
  var SHADE = ['#3f5276', '#4d6290', '#5b719e', '#344463'];
  function personSVG(p) {
    var seat = p.seat, zH = seat ? 1.17 : 1.64;
    var H = prj(p.x, p.y, zH);
    if (!H || H.d < 1.4) return null;
    var B = prj(p.x, p.y, seat ? 0.46 : 0);
    if (!B) return null;
    var s = 0.23 * H.k / 40, ext = Math.min(Math.max(0, (B.y - (H.y + 64 * s)) / s), 46);
    var bot = 100 + ext;
    var d = 'M12,100 C12,84 26,75 40,69 C43,67.5 43,63 43,58 C34,54 30,46 30,36 A20,25 0 0 1 70,36 C70,46 66,54 57,58 C57,63 57,67.5 60,69 C74,75 88,84 88,100 L88,' + (bot - 10).toFixed(1) + ' Q88,' + bot.toFixed(1) + ' 78,' + bot.toFixed(1) + ' L22,' + bot.toFixed(1) + ' Q12,' + bot.toFixed(1) + ' 12,' + (bot - 10).toFixed(1) + ' Z';
    return { svg: '<path transform="translate(' + (H.x - 50 * s).toFixed(1) + ' ' + (H.y - 36 * s).toFixed(1) + ') scale(' + s.toFixed(4) + ')" d="' + d + '" fill="' + SHADE[p.sh] + '" stroke="#fff" stroke-opacity=".85" stroke-width="' + (1.4 / s).toFixed(2) + '" stroke-linejoin="round"/>', hx: H.x, hy: H.y, r: 20 * s };
  }
  function camSVG(list, boxes) {
    var items = [], i;
    for (i = 0; i < POLES.length; i++) items.push({ k: POLES[i][0], s: poleSVG(POLES[i][0], POLES[i][1]) });
    wSeats.concat(mSeats).forEach(function (st) { if (st.x < X1 - 0.1) items.push({ k: st.x, s: seatSVG(st) }); });
    var seen = [];
    list.forEach(function (p) {
      if (p.x > X1 - 0.15) return;
      var q = personSVG(p);
      if (q && q.hx > -8 && q.hx < 488 && q.hy > -8 && q.hy < 308) { items.push({ k: p.seat ? p.x - 0.01 : p.x, s: q.svg }); seen.push(q); }
    });
    items.sort(function (a, b) { return b.k - a.k; });
    var s = '<svg viewBox="0 0 480 300" preserveAspectRatio="xMidYMid slice" role="img" aria-label="' + (boxes ? 'The same cabin frame with a box around each head found' : 'A cabin camera frame, looking back along the aisle of an articulated bus') + '">' + CABIN;
    items.forEach(function (it) { s += it.s; });
    if (boxes) {
      seen.sort(function (a, b) { return a.hy - b.hy; }).forEach(function (q, n) {
        s += '<rect class="box" style="--t:' + (n * 0.03).toFixed(2) + 's" x="' + (q.hx - q.r * 1.5).toFixed(1) + '" y="' + (q.hy - q.r * 1.5).toFixed(1) + '" width="' + (q.r * 3).toFixed(1) + '" height="' + (q.r * 3.3).toFixed(1) + '" rx="2"/>';
      });
    }
    s += '<rect x="10" y="10" width="146" height="22" rx="11" fill="rgba(11,15,23,.62)"/><circle cx="24" cy="21" r="4" fill="#ff5a5f"/><text x="34" y="25" font-size="12" font-weight="700" fill="#fff">CAM 1  front carriage</text></svg>';
    return { svg: s, n: seen.length };
  }

  /* ---------- floor map, the whole bus from above, front on the left ---------- */
  function floorSVG(list) {
    var K = 57, X = function (x) { return 40 + x * K; }, Y = function (y) { return 100 + y * K * 0.96; };
    var s = '<svg viewBox="0 0 1110 224" role="img" aria-label="Floor map of the articulated bus seen from above, front on the left, with one dot for each passenger">';
    s += '<defs><clipPath id="bodyclip"><rect x="40" y="32" width="1026" height="136" rx="30"/></clipPath><pattern id="hatch" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="8" height="8" fill="#e6ecf5"/><rect width="3.5" height="8" fill="#c3cfe3"/></pattern></defs>';
    s += '<rect x="40" y="32" width="1026" height="136" rx="30" fill="#fff" stroke="#93a6c8" stroke-width="2"/>';
    s += '<g clip-path="url(#bodyclip)"><rect x="' + X(1.24) + '" y="32" width="' + (X(BUS.womenTo) - X(1.24)) + '" height="136" fill="#fde8f1"/>' +
      '<rect x="' + X(BUS.joint[0]) + '" y="32" width="' + (X(BUS.joint[1]) - X(BUS.joint[0])) + '" height="136" fill="url(#hatch)"/>' +
      [[1.45, 7.4], [10.06, 7.3]].map(function (c) { return '<polygon points="' + X(c[0]) + ',100 ' + X(c[0] + c[1]) + ',32 ' + X(c[0] + c[1]) + ',168" fill="#1d4a9d" opacity=".075"/>'; }).join('') + '</g>';
    s += '<line x1="' + X(BUS.womenTo) + '" y1="32" x2="' + X(BUS.womenTo) + '" y2="168" stroke="#e58bb4" stroke-width="2" stroke-dasharray="5 5"/>';
    wSeats.concat(mSeats).forEach(function (st) { s += '<rect x="' + (X(st.x) - 11).toFixed(1) + '" y="' + (st.y < 0 ? 36 : 138) + '" width="22" height="26" rx="5" fill="#dfe6f2" stroke="#c2cee3"/>'; });
    BUS.doors.forEach(function (d, i) {
      s += '<rect x="' + X(d[0]) + '" y="165" width="' + (X(d[1]) - X(d[0])) + '" height="6" rx="2" fill="#f5b700"/><text x="' + ((X(d[0]) + X(d[1])) / 2).toFixed(0) + '" y="188" text-anchor="middle" font-size="12" fill="#6b7893">Door ' + (i + 1) + '</text>';
    });
    BUS.cams.forEach(function (c, i) {
      s += '<rect x="' + (X(c) - 9) + '" y="93" width="18" height="14" rx="4" fill="#1d4a9d"/><circle cx="' + X(c) + '" cy="100" r="3.6" fill="#fff"/><text x="' + X(c) + '" y="206" text-anchor="middle" font-size="12" font-weight="700" fill="#1d4a9d">Camera ' + (i + 1) + '</text>';
    });
    s += '<circle cx="' + X(0.72) + '" cy="68" r="10" fill="none" stroke="#93a6c8" stroke-width="2"/><text x="' + X(0.72) + '" y="88" text-anchor="middle" font-size="11" fill="#6b7893">Driver</text>';
    s += '<text x="' + X(1.3) + '" y="22" font-size="14" font-weight="700" fill="#a02a6c">Women\'s area</text><text x="' + X(8.3) + '" y="22" font-size="14" font-weight="700" fill="#1d4a9d">Mixed area</text>';
    s += '<text x="' + ((X(BUS.joint[0]) + X(BUS.joint[1])) / 2) + '" y="188" text-anchor="middle" font-size="12" fill="#6b7893">Joint</text>';
    s += '<text x="40" y="214" font-size="12" fill="#6b7893">Front</text><text x="1066" y="214" text-anchor="end" font-size="12" fill="#6b7893">Rear</text>';
    list.slice().sort(function (a, b) { return a.x - b.x; }).forEach(function (p, n) {
      s += '<circle class="dot" style="--t:' + (0.1 + n * 0.012).toFixed(2) + 's" cx="' + X(p.x).toFixed(1) + '" cy="' + Y(p.y * (p.seat ? 0.92 : 1)).toFixed(1) + '" r="5.4"/>';
    });
    return s + '</svg>';
  }

  /* ---------- the level panel and the two screens ---------- */
  function chip(li) { return '<span class="lv ' + CLS[li] + '"><i><b></b><b></b><b></b><b></b></i>' + STATES[li].name + '</span>'; }
  function area(name, n, a, li) {
    var max = 1.2, c1 = a.seats / a.cap / max * 100, c2 = (a.seats + a.hg / 2) / a.cap / max * 100, lf = Math.min(n / a.cap, max) / max * 100;
    return '<div class="arow"><span class="nm">' + name + '</span>' + chip(li) +
      '<div class="trk" style="--c1:' + c1.toFixed(1) + '%;--c2:' + c2.toFixed(1) + '%;--lf:' + lf.toFixed(1) + '%;--fg:' + FG[li] + '"><u></u><i class="tk" style="left:' + c1.toFixed(1) + '%"></i><i class="tk" style="left:' + c2.toFixed(1) + '%"></i><i class="tk" style="left:83.3%"></i></div>' +
      '<span class="ct"><b>' + n + '</b> passengers</span></div>';
  }
  var SAY = ['Free seats remain', 'Seats taken, room to stand', 'Tight to move', 'No room for more'];
  function levelHTML(st, li, wn, mn, wl, ml) {
    var tot = wn + mn;
    return '<div class="lvhead"><span class="big lv ' + CLS[li] + '"><i><b></b><b></b><b></b><b></b></i>' + st.name + '</span>' +
      '<div class="whole"><b>' + tot + '</b> passengers<small>' + SAY[li] + '</small></div></div>' +
      '<div class="areas">' + area('Women\'s area', wn, AB.women, wl) + area('Mixed area', mn, AB.mixed, ml) + area('Whole bus', tot, AB, li) +
      '<p class="legend">The tinted zones mark the four levels.</p></div>';
  }
  /* ---------- render one state ---------- */
  var tabs = [].slice.call(document.querySelectorAll('.lvtab'));
  var cards = [].slice.call(document.querySelectorAll('.lvcard'));
  var cur = -1;
  function $(sel) { return root.querySelector(sel); }
  function render(li) {
    cur = li;
    var st = STATES[li], list = crowd(st);
    var wl = levelOf(st.w, AB.women), ml = levelOf(st.m, AB.mixed);
    var cam = camSVG(list, false), det = camSVG(list, true);
    $('[data-v=cam]').innerHTML = cam.svg;
    $('[data-v=det]').innerHTML = det.svg;
    $('[data-v=floor]').innerHTML = floorSVG(list);
    $('[data-t=det]').textContent = det.n + ' heads found';
    $('[data-t=floor]').textContent = list.length + ' passengers, both cameras';
    $('[data-v=level]').innerHTML = levelHTML(st, li, st.w, st.m, wl, ml);
    $('[data-v=tv]').innerHTML = '<div class="tvwrap"><div class="tv"><img src="img/tv-' + li + '.webp" alt="The bus stop screen with our bus at ' + st.name + '"></div></div>';
    $('[data-v=ph]').innerHTML = '<div class="phone"><img src="img/phone-' + li + '.webp" alt="The passenger view with our bus at ' + st.name + '"></div>';
    tabs.forEach(function (t, n) { t.setAttribute('aria-pressed', n === li ? 'true' : 'false'); });
    cards.forEach(function (c, n) { c.classList.toggle('on', n === li); c.setAttribute('aria-pressed', n === li ? 'true' : 'false'); });
  }

  var timer = null, manual = false, wrap = document.querySelector('.how');
  function stop() { if (timer) { clearInterval(timer); timer = null; } }
  function play() {
    if (still || manual) return;
    stop();
    timer = setInterval(function () { render((cur + 1) % 4); }, 6000);
    wrap.classList.remove('paused');
  }
  function choose(n) { manual = true; stop(); wrap.classList.add('paused'); render(n); }
  tabs.forEach(function (t, n) { t.addEventListener('click', function () { choose(n); }); });
  cards.forEach(function (c, n) { c.addEventListener('click', function () { choose(n); }); });
  var start = parseInt(params.get('level') || '1', 10);
  render(isNaN(start) ? 1 : Math.max(0, Math.min(3, start)));
  if (still) wrap.classList.add('paused');
  /* start the cycle once the diagram is on screen, so the first state is not wasted */
  if ('IntersectionObserver' in window && !still) {
    var seen = new IntersectionObserver(function (l) { if (l[0].isIntersecting) { play(); seen.disconnect(); } }, { threshold: 0.2 });
    seen.observe(root);
  } else { play(); }
})();
