// Original aircraft mesh. Units are nose-to-tail (x), height (y), and span (z).
// Each ring is a cross section. Shared normals keep the curved metal continuous.
export function aircraftMesh() {
  const vertices = [];
  const silver = 0, satin = 1, graphite = 2, glass = 3, lime = 4, titanium = 5;
  const subtract = (a, b) => a.map((v, i) => v - b[i]);
  const cross = (a, b) => [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]];
  function skin(rings, material, reversed = false) {
    const count = rings[0].length;
    const normals = rings.map((ring, row) => ring.map((_, col) => {
      const along = subtract(rings[Math.min(row + 1, rings.length - 1)][col], rings[Math.max(row - 1, 0)][col]);
      const around = subtract(ring[(col + 1) % count], ring[(col + count - 1) % count]);
      const n = cross(around, along);
      const divisor = (reversed ? -1 : 1) * (Math.hypot(...n) || 1);
      return n.map(v => v / divisor);
    }));
    for (let r = 0; r < rings.length - 1; r++) {
      for (let c = 0; c < count; c++) {
        const next = (c + 1) % count;
        const paint = typeof material === "function" ? material(r, c) : material;
        for (const [i,j] of [[r,c],[r,next],[r+1,c],[r,next],[r+1,next],[r+1,c]]) {
          vertices.push(...rings[i][j], ...normals[i][j], paint);
        }
      }
    }
  }
  // Profiles contain station, height of center, radius vertically and laterally.
  function body(profile, centerZ, paint, segments = 40) {
    const rings = profile.map(([x,y,h,w]) => Array.from({length:segments}, (_,i) => {
      const angle = i * 2 * Math.PI / segments;
      return [x, y + h * Math.cos(angle), centerZ + w * Math.sin(angle)];
    }));
    skin(rings, paint);
  }
  body([[-2.94,.02,.02,.05],[-2.78,.02,.20,.36],[-2.2,.02,.28,.47],[-1.35,.04,.36,.58],
    [-.3,.05,.40,.64],[.55,.08,.37,.57],[1.45,.1,.29,.43],[2.18,.09,.22,.30],
    [2.78,.09,.13,.18],[3.22,.10,.056,.075],[3.57,.12,.002,.003]], 0,
    (r,c) => r>=2 && r<=7 && (c===11 || c===28) ? lime : (r===8 ? satin : silver));

  // Sectioned, swept airfoils with an inset control surface and titanium leading edge.
  const foil = [[0,0],[.05,.59],[.18,.99],[.46,.77],[.72,.43],[.76,.38],[.97,.08],[1,0],[.70,-.33],[.23,-.51],[.035,-.34]];
  function wing(sections, side, vertical = false) {
    const rings = sections.map(([span, leading, trailing, base, thickness]) =>
      foil.map(([chord, height]) => vertical
        ? [leading + chord*(trailing-leading), span, side*(base + height*thickness)]
        : [leading + chord*(trailing-leading), base + height*thickness, side*span]));
    skin(rings, (r,c) => c===0 || c===10 ? titanium : c===5 && r>0 ? satin : silver,
      vertical ? side>0 : side<0);
    const tip = rings[rings.length-1];
    const normal = vertical ? [0,1,0] : [0,0,side];
    for (let i=1; i<tip.length-1; i++) {
      for (const p of [tip[0],tip[i],tip[i+1]]) vertices.push(...p,...normal,satin);
    }
  }
  for (const side of [-1,1]) {
    wing([[.29,1.48,-2.24,-.015,.19],[.76,.68,-2.40,-.035,.155],[1.33,-.04,-2.28,-.065,.11],
      [2.45,-1.60,-2.39,-.09,.058],[2.57,-1.86,-2.38,-.087,.014]],side);
    wing([[.33,-1.67,-2.97,.12,.078],[.71,-1.96,-3.08,.10,.066],[1.38,-2.74,-3.14,.09,.024]],side);
    wing([[.14,-1.38,-2.69,.44,.10],[.58,-1.82,-2.68,.62,.071],[1.13,-2.42,-2.78,.83,.025]],side,true);
    const z = side * .46;
    body([[-2.87,-.10,.21,.19],[-2.59,-.09,.26,.24],[-1.93,-.08,.29,.28],
      [-1.06,-.09,.28,.29],[-.18,-.10,.23,.27],[.43,-.09,.21,.22],[.51,-.09,.005,.006]], z,
      (r) => r===5 ? graphite : satin);
    body([[-3.04,-.10,.19,.18],[-2.92,-.10,.215,.205],[-2.70,-.10,.24,.225]],z,
      (_,c) => c%4===0 ? graphite : titanium, 32);
    // Recess the exhaust throat behind a fluted annular lip.
    body([[-3.046,-.10,.19,.18],[-3.05,-.10,.153,.145],[-2.91,-.10,.123,.116]], z,
      (r,c) => r===0 && c%4!==0 ? titanium : graphite, 32);
    body([[-2.958,-.10,.001,.001],[-2.932,-.10,.058,.052],[-2.908,-.10,.125,.118]],z,
      (r,c) => r===1 && c%4===0 ? titanium : graphite,32);
  }
  // The slightly wider sill also leaves a silver frame around the smoked canopy.
  body([[-.45,.34,.025,.05],[-.17,.38,.14,.26],[.35,.39,.25,.35],[.87,.38,.28,.34],
    [1.22,.36,.23,.30],[1.67,.31,.12,.22],[1.94,.26,.012,.025]],0,titanium);
  body([[-.36,.37,.02,.04],[-.10,.414,.14,.24],[.37,.425,.245,.31],[.83,.41,.28,.32],
    [1.05,.40,.255,.30],[1.09,.397,.25,.30],[1.42,.36,.176,.24],[1.85,.28,.022,.06]],0,
    (r) => r===4 ? titanium : glass);
  return new Float32Array(vertices);
}
