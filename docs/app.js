// Visor 3D de la solución de 5 gateways en Llano Grande y en Los Santos. Datos generados por docs/generar_datos.py.
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";

const COLOR = { con: 0x41b6c4, sin: 0x225ea8, gw: 0xffffcc, tinta: 0x0f2236 };
const lienzo = document.getElementById("escena");
const fmt = (x, d = 1) => x.toFixed(d).replace(".", ",");

let renderer;
try {
  renderer = new THREE.WebGLRenderer({ canvas: lienzo, antialias: true });
} catch (e) {
  document.getElementById("cargando").textContent = "Este navegador no puede mostrar WebGL.";
  throw e;
}
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.outputColorSpace = THREE.SRGBColorSpace;

const escena = new THREE.Scene();
escena.background = new THREE.Color(0xeef5ef);
escena.fog = new THREE.Fog(0xeef5ef, 26, 60);
const camara = new THREE.PerspectiveCamera(42, 1, 0.05, 200);
const controles = new OrbitControls(camara, lienzo);
controles.enableDamping = true;
controles.maxPolarAngle = Math.PI * 0.49;
controles.minDistance = 2;
controles.maxDistance = 30;
controles.autoRotateSpeed = 0.6;

escena.add(new THREE.HemisphereLight(0xffffff, 0x8a857c, 1.6));
const sol = new THREE.DirectionalLight(0xffffff, 1.4);
sol.position.set(-6, 10, -6);
escena.add(sol);

const ZONAS = {
  llano_grande: {
    titulo: "Llano Grande de Cartago",
    nota: "Zona de desarrollo: aquí se entrenó y se ajustó el modelo sustituto.",
  },
  los_santos: {
    titulo: "Los Santos (norte)",
    nota: "Zona de prueba externa: el modelo sustituto nunca vio este terreno al entrenar.",
  },
};
const $ = (id) => document.getElementById(id);

// Estado de la zona cargada
let datos, mde, M, L, z0, paso, nodos = [], gateways = [], etiquetas = [];
let exag = 2;

// Coordenadas: x hacia el este, z hacia el sur (norte = −z), y = altura en km × exageración. Centro en el origen.
const xDeCol = (c) => (c + 0.5) * datos.celda_m / 1000 - L / 2;
const zDeFila = (f) => (f + 0.5) * datos.celda_m / 1000 - L / 2;
const alto = (e) => ((e - z0) / 1000) * exag;

// Elevación interpolada de la malla en (x, z), para que los nodos queden apoyados en la superficie
function elevEn(x, z) {
  const u = Math.min(Math.max((x + L / 2) / paso - 0.5, 0), M - 1.001);
  const v = Math.min(Math.max((z + L / 2) / paso - 0.5, 0), M - 1.001);
  const i = Math.floor(u), j = Math.floor(v), a = u - i, b = v - j;
  const e = (jj, ii) => mde[jj * M + ii];
  return (e(j, i) * (1 - a) + e(j, i + 1) * a) * (1 - b) + (e(j + 1, i) * (1 - a) + e(j + 1, i + 1) * a) * b;
}

// --- terreno (la geometría se rehace al cambiar de zona)
let geo = new THREE.BufferGeometry(), pos = new Float32Array(0);
const matTerreno = new THREE.MeshBasicMaterial();
const terreno = new THREE.Mesh(geo, matTerreno);
escena.add(terreno);
function mallaTerreno() {
  geo.dispose();
  geo = new THREE.BufferGeometry();
  pos = new Float32Array(M * M * 3);
  const uv = new Float32Array(M * M * 2);
  for (let j = 0; j < M; j++) for (let i = 0; i < M; i++) {
    const k = j * M + i;
    pos[3 * k] = (i + 0.5) * paso - L / 2;
    pos[3 * k + 2] = (j + 0.5) * paso - L / 2;
    uv[2 * k] = (i + 0.5) / M;
    uv[2 * k + 1] = 1 - (j + 0.5) / M;
  }
  const idx = [];
  for (let j = 0; j < M - 1; j++) for (let i = 0; i < M - 1; i++) {
    const a = j * M + i, b = a + 1, c = a + M, d = c + 1;
    idx.push(a, c, b, b, c, d);
  }
  geo.setIndex(idx);
  geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  geo.setAttribute("uv", new THREE.BufferAttribute(uv, 2));
  terreno.geometry = geo;
}

// Faldón: paredes laterales hasta la base, para que el bloque se lea como un volumen
const faldon = new THREE.Mesh(new THREE.BufferGeometry(), new THREE.MeshLambertMaterial({ color: 0xd6d3cc, side: THREE.DoubleSide }));
escena.add(faldon);

// --- nodos y gateways (las capas de nodos se rehacen al cambiar de zona, porque cambia su número)
const esfera = new THREE.SphereGeometry(1, 10, 8);
const matCon = new THREE.MeshLambertMaterial({ color: COLOR.con });
const matSin = new THREE.MeshLambertMaterial({ color: COLOR.sin });
let capaCon = new THREE.InstancedMesh(esfera, matCon, 0), capaSin = new THREE.InstancedMesh(esfera, matSin, 0);
const grupoGw = new THREE.Group();
escena.add(grupoGw);
const matMastil = new THREE.MeshLambertMaterial({ color: COLOR.tinta });
const matCono = new THREE.MeshLambertMaterial({ color: COLOR.gw, emissive: 0x5a5a30 });
const matBorde = new THREE.LineBasicMaterial({ color: COLOR.tinta });
const cargador = new THREE.TextureLoader();
const cache = {};

async function leerZona(clave) {
  if (!cache[clave]) {
    const dir = `datos/${clave}/`;
    cache[clave] = Promise.all([
      fetch(dir + "solucion.json").then((r) => r.json()),
      fetch(dir + "mde.bin").then((r) => r.arrayBuffer()),
      cargador.loadAsync(dir + "relieve.jpg"),
    ]).then(([d, buf, tex]) => {
      tex.colorSpace = THREE.SRGBColorSpace;
      tex.anisotropy = renderer.capabilities.getMaxAnisotropy();
      return { d, mde: new Float32Array(buf), tex };
    });
  }
  return cache[clave];
}

async function cargarZona(clave) {
  const z = await leerZona(clave);
  datos = z.d; mde = z.mde;
  M = datos.malla; L = datos.lado_km; z0 = datos.elev_min; paso = L / M;   // km por celda de la malla
  matTerreno.map = z.tex; matTerreno.needsUpdate = true;
  mallaTerreno();

  nodos = datos.nodos.map(([f, c, e, k]) => ({ x: xDeCol(c), z: zDeFila(f), k }));
  const nCon = nodos.filter((n) => n.k).length, nSin = nodos.length - nCon;
  escena.remove(capaCon, capaSin);
  capaCon.dispose(); capaSin.dispose();
  capaCon = new THREE.InstancedMesh(esfera, matCon, nCon);
  capaSin = new THREE.InstancedMesh(esfera, matSin, nSin);
  capaCon.visible = $("ver-con").checked; capaSin.visible = $("ver-sin").checked;
  escena.add(capaCon, capaSin);

  gateways = datos.gateways.map(([f, c, e], i) => ({ x: xDeCol(c), z: zDeFila(f), e, n: i + 1 }));
  etiquetas.forEach((d) => d.remove());
  etiquetas = gateways.map((g) => {
    const d = document.createElement("div");
    d.className = "etiqueta";
    d.textContent = `G${g.n} · ${Math.round(g.e).toLocaleString("es-CR")} m`;
    if (!$("ver-gw").checked) d.style.display = "none";
    document.body.appendChild(d);
    return d;
  });

  const info = ZONAS[clave];
  $("zona-eyebrow").textContent = `LoRaWAN · ${info.titulo}`;
  $("zona-nota").textContent = info.nota;
  $("pct").textContent = fmt((nCon / nodos.length) * 100) + " %";
  $("n-nodos").textContent = String(nodos.length);
  lienzo.setAttribute("aria-label", `Vista 3D interactiva del relieve de ${info.titulo} con nodos y gateways`);
  $("lbl-con").textContent = `Nodo con señal (${nCon})`;
  $("lbl-sin").textContent = `Nodo sin señal (${nSin})`;
  $("lbl-gw").textContent = `Gateway optimizado (${gateways.length})`;
  document.title = `${info.titulo} en 3D · gateways LoRaWAN optimizados`;
  document.querySelectorAll("[data-zona]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.zona === clave)));
  construir();
}

const tmp = new THREE.Object3D();
function construir() {
  // terreno
  for (let k = 0; k < M * M; k++) pos[3 * k + 1] = alto(mde[k]);
  geo.attributes.position.needsUpdate = true;
  geo.computeBoundingSphere();
  // faldón (cuatro lados)
  const base = -0.15, lados = [];
  const borde = (ii, jj) => [(ii + 0.5) * paso - L / 2, alto(mde[jj * M + ii]), (jj + 0.5) * paso - L / 2];
  const tramo = (p, q) => lados.push(p[0], p[1], p[2], q[0], q[1], q[2], p[0], base, p[2], q[0], q[1], q[2], q[0], base, q[2], p[0], base, p[2]);
  for (let t = 0; t < M - 1; t++) {
    tramo(borde(t, 0), borde(t + 1, 0)); tramo(borde(t, M - 1), borde(t + 1, M - 1));
    tramo(borde(0, t), borde(0, t + 1)); tramo(borde(M - 1, t), borde(M - 1, t + 1));
  }
  faldon.geometry.dispose();
  faldon.geometry = new THREE.BufferGeometry().setAttribute("position", new THREE.Float32BufferAttribute(lados, 3));
  faldon.geometry.computeVertexNormals();
  // nodos
  let ic = 0, is = 0;
  for (const n of nodos) {
    const y = alto(elevEn(n.x, n.z));
    const r = n.k ? 0.032 : 0.05;
    tmp.position.set(n.x, y + r * 0.6, n.z);
    tmp.scale.setScalar(r);
    tmp.updateMatrix();
    if (n.k) capaCon.setMatrixAt(ic++, tmp.matrix); else capaSin.setMatrixAt(is++, tmp.matrix);
  }
  capaCon.instanceMatrix.needsUpdate = capaSin.instanceMatrix.needsUpdate = true;
  capaCon.computeBoundingSphere(); capaSin.computeBoundingSphere();
  // gateways: mástil + cono (la altura del mástil está exagerada para que se vea; la antena real mide 4 m)
  grupoGw.clear();
  for (const g of gateways) {
    const y = alto(elevEn(g.x, g.z));
    const mastil = new THREE.Mesh(new THREE.CylinderGeometry(0.018, 0.018, 0.45, 8), matMastil);
    mastil.position.set(g.x, y + 0.225, g.z);
    const conoGeo = new THREE.ConeGeometry(0.16, 0.3, 3);
    const cono = new THREE.Mesh(conoGeo, matCono);
    cono.position.set(g.x, y + 0.6, g.z);
    const aristas = new THREE.LineSegments(new THREE.EdgesGeometry(conoGeo), matBorde);
    aristas.position.copy(cono.position);
    const anillo = new THREE.Mesh(new THREE.RingGeometry(0.12, 0.17, 32), new THREE.MeshBasicMaterial({ color: COLOR.tinta, side: THREE.DoubleSide }));
    anillo.rotation.x = -Math.PI / 2;
    anillo.position.set(g.x, y + 0.01, g.z);
    grupoGw.add(mastil, cono, aristas, anillo);
    g.y = y + 0.8;
  }
}


// --- interfaz
$("ver-con").addEventListener("change", (e) => (capaCon.visible = e.target.checked));
$("ver-sin").addEventListener("change", (e) => (capaSin.visible = e.target.checked));
$("ver-gw").addEventListener("change", (e) => {
  grupoGw.visible = e.target.checked;
  etiquetas.forEach((d) => (d.style.display = e.target.checked ? "" : "none"));
});
$("exag").addEventListener("input", (e) => {
  exag = parseFloat(e.target.value);
  $("exag-v").textContent = fmt(exag) + "×";
  construir();
});
const reducido = matchMedia("(prefers-reduced-motion: reduce)").matches;
const girar = $("girar");
function setGiro(on) { controles.autoRotate = on; girar.setAttribute("aria-pressed", String(on)); }
girar.addEventListener("click", () => setGiro(!controles.autoRotate));
function vista(tipo) {
  const alturaMedia = alto((datos.elev_min + datos.elev_max) / 2);
  controles.target.set(0, alturaMedia * 0.6, 0);
  // distancia que encuadra el bloque de 10 km según la proporción de la pantalla
  const k = Math.max(1, 1.25 / camara.aspect);
  if (tipo === "cenital") camara.position.set(0, 19 * k, 0.01);
  else camara.position.set(0, 0, 1).applyAxisAngle(new THREE.Vector3(0, 1, 0), 0.55)
    .multiplyScalar(13.5 * k).add(new THREE.Vector3(0, 10 * k, 0));
  controles.update();
}
$("inicio").addEventListener("click", () => vista("inicio"));
$("cenital").addEventListener("click", () => vista("cenital"));
const panel = $("panel"), plegar = $("plegar");
function setPlegado(pl) {
  panel.classList.toggle("plegado", pl);
  plegar.textContent = pl ? "Más" : "Menos";
  plegar.setAttribute("aria-expanded", String(!pl));
}
plegar.addEventListener("click", () => setPlegado(!panel.classList.contains("plegado")));
if (matchMedia("(max-width: 640px)").matches) setPlegado(true);   // en el teléfono empieza plegado
controles.addEventListener("start", () => setGiro(false));

const deHash = () => { const c = location.hash.slice(1).replace("-", "_"); return c in ZONAS ? c : "llano_grande"; };   // #los-santos
let zonaActual = deHash();
async function irAZona(clave) {
  zonaActual = clave;
  $("zonas").setAttribute("aria-busy", "true");
  await cargarZona(clave);
  $("zonas").setAttribute("aria-busy", "false");
  vista("inicio");
  leerZona(clave === "llano_grande" ? "los_santos" : "llano_grande");   // precarga la otra zona
}
document.querySelectorAll("[data-zona]").forEach((b) => b.addEventListener("click", () => {
  if (b.dataset.zona === zonaActual) return;
  history.replaceState(null, "", "#" + b.dataset.zona.replace("_", "-"));
  irAZona(b.dataset.zona);
}));
addEventListener("hashchange", () => { if (deHash() !== zonaActual) irAZona(deHash()); });

ajustar();
await irAZona(zonaActual);
if (!reducido) setGiro(true);
$("cargando").remove();

// --- bucle
const aguja = document.getElementById("aguja");
const v = new THREE.Vector3();
function ajustar() {
  const w = lienzo.clientWidth, h = lienzo.clientHeight;
  if (lienzo.width !== Math.floor(w * renderer.getPixelRatio()) || lienzo.height !== Math.floor(h * renderer.getPixelRatio())) {
    renderer.setSize(w, h, false);
    camara.aspect = w / h;
    camara.updateProjectionMatrix();
  }
}
renderer.setAnimationLoop(() => {
  ajustar();
  controles.update();
  renderer.render(escena, camara);
  // brújula: el norte es −z
  const az = controles.getAzimuthalAngle();
  aguja.setAttribute("transform", `rotate(${(az * 180) / Math.PI} 20 20)`);
  // etiquetas de los gateways
  const w = lienzo.clientWidth, h = lienzo.clientHeight;
  gateways.forEach((g, i) => {
    v.set(g.x, g.y, g.z).project(camara);
    const d = etiquetas[i];
    if (v.z > 1 || !grupoGw.visible) { d.style.visibility = "hidden"; return; }
    d.style.visibility = "visible";
    d.style.left = `${((v.x + 1) / 2) * w}px`;
    d.style.top = `${((1 - v.y) / 2) * h}px`;
  });
});
