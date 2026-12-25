// The indexed product data travels with the manual, including for file:// use.
function setupViewer(assembly) {
  const stage = document.querySelector('#stage');
  const canvas = stage.querySelector('canvas');
  const gl = canvas.getContext('webgl', { alpha: true, antialias: true, preserveDrawingBuffer: true });
  const fallback = stage.querySelector('.fallback');
  if (!gl) {
    fallback.querySelector('span').textContent = '浏览器没有启用 WebGL，以下显示静态分解图。可另开 Blender 模型。';
    return;
  }
  function shader(kind, source) {
    const obj = gl.createShader(kind);
    gl.shaderSource(obj, source);
    gl.compileShader(obj);
    if (!gl.getShaderParameter(obj, gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(obj));
    return obj;
  }
  const program = gl.createProgram();
  gl.attachShader(program, shader(gl.VERTEX_SHADER, `
    attribute vec3 position, normal;
    uniform vec3 right, up, eye, offset, paint;
    uniform vec2 scale;
    varying vec3 color;
    void main() {
      vec3 p = position*.01 + offset;
      gl_Position = vec4(vec2(dot(p,right),dot(p,up))*scale, -dot(p,eye)/1000., 1.);
      vec3 n = normalize(vec3(dot(normal,right),dot(normal,up),dot(normal,eye)));
      vec3 l = normalize(vec3(-.4,.8,.7));
      float diffuse = max(0.,dot(n,l));
      float rim = pow(1.-abs(n.z), 3.);
      float shine = pow(max(0.,dot(n,normalize(l+vec3(0.,0.,1.)))), 42.);
      color = paint*(.71+.31*diffuse+.13*n.y) + vec3(.18*shine+.07*rim);
    }`));
  gl.attachShader(program, shader(gl.FRAGMENT_SHADER, `
    precision mediump float;
    varying vec3 color;
    void main(){gl_FragColor=vec4(color,1.);}`));
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(program));
  gl.useProgram(program);
  gl.enable(gl.DEPTH_TEST);
  const locations = {};
  for (const u of ['right', 'up', 'eye', 'paint', 'offset', 'scale'])
    locations[u] = gl.getUniformLocation(program, u);
  const bytes = Uint8Array.from(atob(assembly.buffer), c => c.charCodeAt(0));
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, bytes, gl.STATIC_DRAW);
  for (const [key, off] of [['position', 0], ['normal', 6]]) {
    const id = gl.getAttribLocation(program, key);
    gl.enableVertexAttribArray(id);
    gl.vertexAttribPointer(id, 3, gl.SHORT, false, 12, off);
  }
  fallback.hidden = true;
  stage.classList.add('live');
  document.querySelectorAll('.focus-part').forEach(b => { b.hidden = false; });
  const explode = document.querySelector('#explode');
  const zoom = document.querySelector('#zoom');
  const select = document.querySelector('#part');
  const status = document.querySelector('#view-state');
  const buttons = document.querySelectorAll('[data-pose]');
  let yaw, pitch, mode;
  function draw() {
    const r = Math.min(2, devicePixelRatio);
    const w = Math.max(1, Math.round(canvas.clientWidth*r));
    const h = Math.max(1, Math.round(canvas.clientHeight*r));
    if (w !== canvas.width || h !== canvas.height) {
      canvas.width = w;
      canvas.height = h;
    }
    gl.viewport(0, 0, w, h);
    const c = Math.cos(yaw), s = Math.sin(yaw), u = Math.sin(pitch), v = Math.cos(pitch);
    const right = [c,s,0], up = [-u*s,u*c,v], forward = [v*s,-v*c,u];
    gl.uniform3fv(locations.right, right);
    gl.uniform3fv(locations.up, up);
    gl.uniform3fv(locations.eye, forward);
    const selected = assembly.nodes.find(n => n.code && n.code === select.value);
    const show = selected ? [selected] : assembly.nodes.filter(n =>
      mode === 'core' ? ['drive','rotor','circuit'].includes(n.group) : (!+explode.value || n.group !== 'soft'));
    const spread = selected ? 0 : +explode.value/100;
    const min = [Infinity,Infinity,Infinity], max = [-Infinity,-Infinity,-Infinity];
    for (const n of show) {
      for (let i=0; i<3; i++) {
        const d = n.delta[i]*spread;
        min[i] = Math.min(min[i], n.box[i]+d);
        max[i] = Math.max(max[i], n.box[i+3]+d);
      }
    }
    const ctr = min.map((a,i) => (a+max[i])/2);
    const extent = basis => basis.reduce((z, f, i) => z+Math.abs(f)*(max[i]-min[i]), 0);
    const unit = 1.84 * (+zoom.value/100) / Math.max(extent(right)/w, extent(up)/h);
    gl.uniform2f(locations.scale, unit/w, unit/h);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    for (const n of show) {
      gl.uniform3fv(locations.paint, n.rgb);
      gl.uniform3fv(locations.offset, n.delta.map((a,i) => a*spread-ctr[i]));
      gl.drawArrays(gl.TRIANGLES, n.start, n.count);
    }
    status.textContent = selected ? `${selected.code}  ·  ${selected.label}  /  单件` :
      `${mode === 'core' ? '传动与电路' : spread ? '分解示意' : '装配位置'}  ·  ${show.length} 个对象`;
    explode.disabled = !!selected;
    for (const b of buttons) {
      const on = !selected && (mode === 'core' ? b.dataset.pose === 'core' :
        b.dataset.pose === (spread ? 'split' : 'whole'));
      b.setAttribute('aria-pressed', String(on));
    }
  }
  function pose(view, part='') {
    mode = view;
    select.value = part;
    const az = assembly.view.az;
    yaw = (view === 'core' ? 35 : az)*Math.PI/180;
    pitch = assembly.view.el*Math.PI/180;
    zoom.value = 100;
    explode.value = view === 'split' ? 120 : 0;
    draw();
  }
  buttons.forEach(b => b.onclick = () => pose(b.dataset.pose));
  for (const b of document.querySelectorAll('.focus-part')) {
    b.onclick = () => {
      pose('whole', b.dataset.part);
      document.querySelector('#model').scrollIntoView({block:'start'});
    };
  }
  select.onchange = () => pose('whole', select.value);
  explode.oninput = zoom.oninput = draw;
  let last;
  canvas.onpointerdown = e => {
    canvas.setPointerCapture(e.pointerId);
    last = [e.clientX, e.clientY];
  };
  canvas.onpointermove = e => {
    if (!last || !canvas.hasPointerCapture(e.pointerId)) return;
    yaw -= (e.clientX-last[0])*.012;
    pitch = Math.max(-1.55, Math.min(1.55, pitch+(e.clientY-last[1])*.012));
    last = [e.clientX, e.clientY];
    draw();
  };
  canvas.onlostpointercapture = () => { last = null; };
  canvas.onkeydown = e => {
    if (!['ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(e.key)) return;
    e.preventDefault();
    yaw += e.key === 'ArrowRight' ? -.16 : e.key === 'ArrowLeft' ? .16 : 0;
    pitch = Math.max(-1.55, Math.min(1.55, pitch+(e.key === 'ArrowUp' ? .16 : e.key === 'ArrowDown' ? -.16 : 0)));
    draw();
  };
  canvas.onwebglcontextlost = () => {
    stage.classList.remove('live');
    document.querySelectorAll('.focus-part').forEach(b => { b.hidden = true; });
    fallback.hidden = false;
    fallback.querySelector('span').textContent = '三维上下文丢失，已切换分解图。请重新载入页面。';
  };
  pose('whole');
  new ResizeObserver(draw).observe(canvas);
}

const film = document.querySelector('#film');
const filmError = document.querySelector('#film-error');
const jumps = document.querySelectorAll('[data-seek]');
function setupFilm(data) {
  // Embedded browsers may provide a WebM stream decoder but no standalone file demuxer.
  const type = 'video/webm; codecs="vp8,vorbis"';
  if (typeof MediaSource === 'undefined' || !MediaSource.isTypeSupported(type)) {
    film.src = 'operation.mp4';
    return;
  }
  const stream = new MediaSource();
  stream.addEventListener('sourceopen', () => {
    const buffer = stream.addSourceBuffer(type);
    buffer.addEventListener('error', () => { filmError.hidden = false; });
    buffer.addEventListener('updateend', () => {
      if (stream.readyState === 'open') stream.endOfStream();
    }, {once:true});
    const raw = atob(data);
    const bytes = new Uint8Array(raw.length);
    for (let i = 0; i < raw.length; i++) bytes[i] = raw.charCodeAt(i);
    buffer.appendBuffer(bytes);
  }, {once:true});
  film.src = URL.createObjectURL(stream);
}
film.addEventListener('error', () => { filmError.hidden = false; });
film.addEventListener('timeupdate', () => {
  for (const b of jumps) {
    const current = +b.dataset.seek;
    b.setAttribute('aria-pressed', String(film.currentTime >= current && film.currentTime < current+6));
  }
});
for (const b of jumps) {
  b.onclick = async () => {
    film.currentTime = +b.dataset.seek;
    try { await film.play(); }
    catch (err) {
      if (err.name !== 'AbortError') {
        filmError.hidden = false;
        console.error(err);
      }
    }
  };
}
const checklist = [...document.querySelectorAll('input[type=checkbox]')];
function update() {
  document.querySelector('#done').textContent =
    `已核对 ${checklist.filter(x => x.checked).length} / ${checklist.length} 项`;
}
checklist.forEach(x => x.onchange = update);
update();
