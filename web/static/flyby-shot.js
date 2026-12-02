// A level-horizon tracking head on a translating camera dolly.
// Coordinates: x forward along the pass, y up, z toward the entry camera.
const clamp = value => Math.max(0, Math.min(1, value));
const ease = value => value * value * (3 - 2 * value);
const rollStart = .84;
const rollDuration = .75;
const accelerationStart = 1.46;

export function flybyShot(time, aspect) {
  const entry = clamp(time / rollStart);
  const roll = ease(clamp((time - rollStart) / rollDuration));
  const exit = clamp((time - accelerationStart) / (2.8 - accelerationStart));
  const catchUp = 1 - (1 - entry) ** 3;
  const overtake = exit * exit;
  const portrait = clamp((1.2 - aspect) / .74);

  // Aircraft accelerates along its heading. The camera truck keeps its cruising speed.
  const cruise = 4.4 * time;
  const travel = cruise + 41 * overtake;
  const heading = -.28;
  const pitch = .25 + .055 * ease(exit);
  const aircraft = [travel, travel * .27, travel * Math.tan(heading)];
  const camera = [
    cruise + 8.1 - 5.8 * ease(entry) - 1.1 * roll,
    cruise * .27 - .8 + 4.35 * catchUp + .55 * roll,
    cruise * Math.tan(heading) + 9.8 + .8 * portrait
  ];

  // Keep a steady diagonal drift under the entry and exit curves. The tracking
  // camera keeps moving through the roll and the jet starts pulling away before it levels.
  const screenX = -1.64 + 1.22 * catchUp + .30 * time + .71 * overtake;
  const screenY = -1.03 + .75 * catchUp + .22 * time + .70 * overtake;
  const tanHalfFov = .47 / Math.min(1.32, aspect);
  const a = screenX * tanHalfFov * aspect;
  const b = screenY * tanHalfFov;
  const delta = aircraft.map((v,i) => v-camera[i]);
  const elevation = Math.asin(Math.max(-1,Math.min(1,
    delta[1] * Math.hypot(1,a,b) / (Math.hypot(...delta)*Math.hypot(1,b))))) - Math.atan(b);
  const yaw = Math.atan2(delta[0],-delta[2]) - Math.atan2(a, Math.cos(elevation)-b*Math.sin(elevation));
  const cy = Math.cos(yaw), sy = Math.sin(yaw), cp = Math.cos(elevation), sp = Math.sin(elevation);
  return {
    aircraft, camera, heading, pitch, bank: -.12 + 2*Math.PI*roll + .12*ease(exit),
    right: [cy,0,sy], up: [-sy*sp,cp,cy*sp], forward: [sy*cp,sp,-cy*cp],
    tanHalfFov, vapor: Math.sin(Math.PI*exit)**.8, blur: .75 * ease(exit)
  };
}
