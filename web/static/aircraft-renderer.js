import { aircraftMesh } from "./aircraft-model.js";
import { flybyShot } from "./flyby-shot.js";

const vertexSource = `
  attribute vec3 position, normal;
  attribute float material;
  uniform vec3 aircraft, camera, right, up, forward;
  uniform float bank, pitch, heading, aspect, tanHalfFov, vapor;
  varying vec3 worldNormal, local, world;
  varying float finish;
  mat2 turn(float a) { return mat2(cos(a),sin(a),-sin(a),cos(a)); }
  vec3 orient(vec3 p) {
    p.yz = turn(bank)*p.yz;
    p.xy = turn(pitch)*p.xy;
    p.xz = turn(heading)*p.xz;
    return p;
  }
  void main() {
    local = position;
    vec3 p = position;
    if (material>5.5) p.x = -3.02 + (p.x+3.02)*vapor;
    world = aircraft + orient(p);
    worldNormal = orient(normal);
    finish = material;
    vec3 ray = world-camera;
    float depth = dot(ray,forward);
    // Perspective frustum, near 0.1 and far 120.
    gl_Position = vec4(dot(ray,right)/(tanHalfFov*aspect),dot(ray,up)/tanHalfFov,
      (120.1*depth-24.0)/119.9, depth);
  }
`;

const fragmentSource = `
  precision highp float;
  varying vec3 worldNormal, local, world;
  varying float finish;
  uniform vec3 camera;
  uniform float vapor;
  void main() {
    if (finish>5.5) {
      float age = clamp((-local.x-3.02)/7.5,0.,1.);
      float rounded = abs(dot(normalize(worldNormal),normalize(camera-world)));
      gl_FragColor = vec4(.78,.88,.95,.15*vapor*(.2+.8*rounded)*(1.-smoothstep(.02,1.,age)));
      return;
    }
    vec3 n = normalize(worldNormal), view = normalize(camera-world);
    vec3 r = reflect(-view,n);
    float grain = sin(local.z*117.+local.y*65.+1.7*sin(local.x*4.));
    float fresnel = pow(1.-abs(dot(n,view)),3.);
    float sky = smoothstep(-.62,.86,r.y);
    float strip = exp(-abs(r.y-.37*r.x-.30)*(18.+3.*grain));
    float rim = smoothstep(.43,.91,dot(r,normalize(vec3(-.45,.54,-.71))));
    float diffuse = .5+.5*dot(n,normalize(vec3(.1,.87,.43)));
    vec3 metal = mix(vec3(.20,.24,.31),vec3(.72,.79,.86),sky)*(.74+.29*diffuse);
    metal += vec3(.50,.52,.49)*strip + vec3(.27,.36,.46)*(rim+fresnel*.8);
    metal *= 1.+.012*grain;
    // Scribed access panels follow the sweep and terminate inboard of the tip.
    float span = abs(local.z);
    float wingPanel = smoothstep(.75,.85,span)*(1.-smoothstep(2.27,2.4,span));
    float hinge = 1.-smoothstep(.005,.019,abs(local.x+1.85+.15*span));
    float joint = (1.-smoothstep(.004,.014,abs(span-1.52)))*smoothstep(-2.21,-2.04,local.x);
    metal *= 1.-.24*wingPanel*max(hinge,joint);
    if (finish>.5 && finish<1.5) metal *= .77;
    if (finish>1.5 && finish<2.5) metal *= .18;
    if (finish>2.5 && finish<3.5) {
      metal = mix(vec3(.018,.038,.056),vec3(.093,.19,.235),sky) +
        vec3(.57,.77,.86)*strip + fresnel*vec3(.25,.39,.47);
    }
    if (finish>3.5 && finish<4.5) metal = vec3(.76,.90,.35)*(.62+.36*diffuse);
    if (finish>4.5) metal *= vec3(.62,.65,.69);
    gl_FragColor = vec4(metal,1.);
  }
`;

// Two short tapered wisps in model space, rooted at the exhausts so the
// same camera perspective foreshortens them as the aircraft recedes.
function vaporMesh() {
  const points = [];
  function section(t, side, slice) {
    const angle = slice*Math.PI/4;
    const radius = .026 + .11*Math.sin(t*Math.PI);
    return [-3.02-7.5*t, -.10 + Math.cos(angle)*radius + .18*t*t,
      side*(.46+.10*t) + Math.sin(angle)*radius, 0,Math.cos(angle),Math.sin(angle),6];
  }
  for (const side of [-1,1]) {
    for (let i=0;i<8;i++) {
      for (let s=0;s<8;s++) {
        const a=section(i/8,side,s), b=section(i/8,side,s+1);
        const c=section((i+1)/8,side,s), d=section((i+1)/8,side,s+1);
        points.push(...a,...b,...c,...b,...d,...c);
      }
    }
  }
  return points;
}

export function createAircraft(canvas) {
  const gl = canvas.getContext("webgl", {alpha:true, antialias:true, powerPreference:"low-power"});
  if (!gl) throw new Error("WebGL unavailable");
  const shaders = [];
  const program = gl.createProgram();
  const buffer = gl.createBuffer();
  function dispose() {
    gl.deleteBuffer(buffer);
    gl.deleteProgram(program);
    shaders.forEach(shader => gl.deleteShader(shader));
    gl.getExtension("WEBGL_lose_context")?.loseContext();
  }
  try {
    for (const [type,source] of [[gl.VERTEX_SHADER,vertexSource],[gl.FRAGMENT_SHADER,fragmentSource]]) {
      const shader = gl.createShader(type);
      shaders.push(shader);
      gl.shaderSource(shader,source);
      gl.compileShader(shader);
      gl.attachShader(program,shader);
    }
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program,gl.LINK_STATUS)) throw new Error("Aircraft shader unavailable");
    gl.useProgram(program);
    const mesh = aircraftMesh(), trail = vaporMesh();
    const geometry = new Float32Array(mesh.length + trail.length);
    geometry.set(mesh);
    geometry.set(trail,mesh.length);
    gl.bindBuffer(gl.ARRAY_BUFFER,buffer);
    gl.bufferData(gl.ARRAY_BUFFER,geometry,gl.STATIC_DRAW);
    for (const [name,size,offset] of [["position",3,0],["normal",3,12],["material",1,24]]) {
      const index = gl.getAttribLocation(program,name);
      gl.enableVertexAttribArray(index);
      gl.vertexAttribPointer(index,size,gl.FLOAT,false,28,offset);
    }
    gl.enable(gl.DEPTH_TEST);
    gl.blendFuncSeparate(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA,gl.ONE,gl.ONE_MINUS_SRC_ALPHA);
    const vectors = ["aircraft","camera","right","up","forward"];
    const scalars = ["bank","pitch","heading","tanHalfFov","vapor"];
    const uniform = Object.fromEntries([...vectors,...scalars,"aspect"].map(name=>[name,gl.getUniformLocation(program,name)]));
    function draw(time) {
      const w=canvas.clientWidth, h=canvas.clientHeight;
      if (!w || !h) return;
      const scale = Math.min(devicePixelRatio || 1,1.5, Math.sqrt(1400000/(w*h)));
      const width = Math.max(1,Math.round(w*scale)), height = Math.max(1,Math.round(h*scale));
      if (canvas.width!==width || canvas.height!==height) {
        canvas.width=width;
        canvas.height=height;
        gl.viewport(0,0,width,height);
      }
      const shot = flybyShot(time,w/h);
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      gl.uniform1f(uniform.aspect,w/h);
      for (const name of vectors) gl.uniform3fv(uniform[name],shot[name]);
      for (const name of scalars) gl.uniform1f(uniform[name],shot[name]);
      gl.drawArrays(gl.TRIANGLES,0,mesh.length/7);
      if (shot.vapor>.005) {
        gl.depthMask(false);
        gl.enable(gl.BLEND);
        gl.drawArrays(gl.TRIANGLES,mesh.length/7,trail.length/7);
        gl.disable(gl.BLEND);
        gl.depthMask(true);
      }
      canvas.style.filter = shot.blur>.05 ? "blur("+shot.blur.toFixed(2)+"px)" : "";
    }
    return {draw,dispose};
  } catch (error) {
    dispose();
    throw error;
  }
}
