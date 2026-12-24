import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { useEffect, useMemo, useRef } from 'react';
import * as THREE from 'three';
import { RotateCcw } from 'lucide-react';
import landDots from '../graphics/landDots.json';
import { useJarvis } from '../stores/useJarvis';
import { audioBus } from '../audio/audioEngine';

const RADIUS = 1;
const clamp = (v: number, lo: number, hi: number) => Math.max(lo, Math.min(hi, v));

function latLonToVec3(lat: number, lon: number, r = RADIUS): THREE.Vector3 {
  const phi = ((90 - lat) * Math.PI) / 180;
  const theta = ((lon + 180) * Math.PI) / 180;
  return new THREE.Vector3(-r * Math.sin(phi) * Math.cos(theta), r * Math.cos(phi), r * Math.sin(phi) * Math.sin(theta));
}

interface GlobeControls {
  rotY: number;
  rotX: number;
  dist: number;
  velY: number;
  velX: number;
  dragging: boolean;
  reset: () => void;
}

const CITY_NODES: { name: string; lat: number; lon: number }[] = [
  { name: 'London', lat: 51.5072, lon: -0.1276 },
  { name: 'New York', lat: 40.7128, lon: -74.006 },
  { name: 'Dubai', lat: 25.2048, lon: 55.2708 },
  { name: 'Tokyo', lat: 35.6762, lon: 139.6503 },
  { name: 'Sydney', lat: -33.8688, lon: 151.2093 },
  { name: 'Karachi', lat: 24.8607, lon: 67.0011 },
  { name: 'Sao Paulo', lat: -23.5505, lon: -46.6333 },
  { name: 'Los Angeles', lat: 34.0522, lon: -118.2437 },
  { name: 'Singapore', lat: 1.3521, lon: 103.8198 },
  { name: 'Berlin', lat: 52.52, lon: 13.405 },
  { name: 'Cape Town', lat: -33.9249, lon: 18.4241 },
  { name: 'Mumbai', lat: 19.076, lon: 72.8777 },
  { name: 'Cairo', lat: 30.0444, lon: 31.2357 },
  { name: 'Moscow', lat: 55.7558, lon: 37.6173 },
];
const ARCS: [number, number][] = [
  [0, 1], [0, 2], [0, 3], [0, 4], [0, 5], [1, 7], [2, 11], [3, 8], [4, 10],
  [6, 1], [9, 2], [11, 3], [7, 4], [8, 10], [12, 9], [13, 3], [5, 8], [12, 0],
];

const RING_DEFS = [
  { r: 1.21, tube: 0.0035, rot: [1.25, 0.2, 0.1] as [number, number, number], speed: 0.12, opacity: 0.55 },
  { r: 1.29, tube: 0.0025, rot: [1.45, -0.35, 0.25] as [number, number, number], speed: -0.09, opacity: 0.4 },
  { r: 1.38, tube: 0.004, rot: [1.1, 0.55, -0.15] as [number, number, number], speed: 0.06, opacity: 0.5 },
  { r: 1.5, tube: 0.0018, rot: [1.55, 0.1, 0.4] as [number, number, number], speed: -0.04, opacity: 0.3 },
];

function buildArcGeometry(a: THREE.Vector3, b: THREE.Vector3): { curve: THREE.QuadraticBezierCurve3; geometry: THREE.BufferGeometry } {
  const mid = a.clone().add(b).multiplyScalar(0.5);
  const dist = a.distanceTo(b);
  const altitude = 1.05 + dist * 0.22;
  mid.normalize().multiplyScalar(altitude);
  const curve = new THREE.QuadraticBezierCurve3(a, mid, b);
  const pts = curve.getPoints(44);
  return { curve, geometry: new THREE.BufferGeometry().setFromPoints(pts) };
}

function Atmosphere({ color, opacityRef }: { color: string; opacityRef: React.MutableRefObject<number> }) {
  const uniforms = useMemo(
    () => ({
      uColor: { value: new THREE.Color(color) },
      uIntensity: { value: 0.6 },
    }),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [],
  );
  useFrame(() => {
    uniforms.uIntensity.value = opacityRef.current;
  });
  useEffect(() => {
    return () => {
      uniforms.uColor.value = new THREE.Color(color);
    };
  }, [color, uniforms]);
  return (
    <mesh scale={1.22}>
      <sphereGeometry args={[RADIUS, 64, 64]} />
      <shaderMaterial
        transparent
        depthWrite={false}
        side={THREE.BackSide}
        blending={THREE.AdditiveBlending}
        uniforms={uniforms}
        vertexShader={`
          varying vec3 vNormal;
          varying vec3 vView;
          void main() {
            vNormal = normalize(normalMatrix * normal);
            vec4 mv = modelViewMatrix * vec4(position, 1.0);
            vView = normalize(-mv.xyz);
            gl_Position = projectionMatrix * mv;
          }
        `}
        fragmentShader={`
          uniform vec3 uColor;
          uniform float uIntensity;
          varying vec3 vNormal;
          varying vec3 vView;
          void main() {
            float rim = 1.0 - abs(dot(normalize(vNormal), normalize(vView)));
            float glow = pow(rim, 3.2) * uIntensity;
            gl_FragColor = vec4(uColor, glow);
          }
        `}
      />
    </mesh>
  );
}

function Scene({ controls, aiState, quality, reducedMotion }: { controls: React.MutableRefObject<GlobeControls>; aiState: string; quality: string; reducedMotion: boolean }) {
  const globeRef = useRef<THREE.Group>(null);
  const ringsRef = useRef<THREE.Group>(null);
  const particlesRef = useRef<THREE.Group>(null);
  const scanRef = useRef<THREE.Mesh>(null);
  const pointsMat = useRef<THREE.PointsMaterial>(null);
  const pulseMeshes = useRef<(THREE.Mesh | null)[]>([]);
  const opacityRef = useRef(0.65);
  const { camera, gl } = useThree();
  const stateRef = useRef(aiState);
  stateRef.current = aiState;
  const speedRef = useRef(1);

  // ---- geometry ----
  const pointPositions = useMemo(() => {
    const step = quality === 'low' ? 2 : 1;
    const arr: number[] = [];
    const dots = landDots as number[][];
    for (let i = 0; i < dots.length; i += step) {
      const v = latLonToVec3(dots[i][1], dots[i][0], RADIUS * 1.003);
      arr.push(v.x, v.y, v.z);
    }
    return new Float32Array(arr);
  }, [quality]);

  const gridGeometry = useMemo(() => {
    const verts: number[] = [];
    for (let lat = -60; lat <= 60; lat += 30) {
      let prev: THREE.Vector3 | null = null;
      for (let lon = -180; lon <= 180; lon += 6) {
        const p = latLonToVec3(lat, lon, RADIUS * 1.001);
        if (prev) verts.push(prev.x, prev.y, prev.z, p.x, p.y, p.z);
        prev = p;
      }
    }
    for (let lon = -180; lon < 180; lon += 30) {
      let prev: THREE.Vector3 | null = null;
      for (let lat = -84; lat <= 84; lat += 6) {
        const p = latLonToVec3(lat, lon, RADIUS * 1.001);
        if (prev) verts.push(prev.x, prev.y, prev.z, p.x, p.y, p.z);
        prev = p;
      }
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(verts, 3));
    return g;
  }, []);

  const arcs = useMemo(() => {
    const nodes = CITY_NODES.map((c) => latLonToVec3(c.lat, c.lon, RADIUS * 1.006));
    return ARCS.map(([i, j]) => buildArcGeometry(nodes[i], nodes[j]));
  }, []);

  const arcLines = useMemo(
    () => arcs.map((arc, i) => new THREE.Line(arc.geometry, new THREE.LineBasicMaterial({ color: i % 3 === 0 ? '#5FF7FF' : '#00B7FF', transparent: true, opacity: 0.34, blending: THREE.AdditiveBlending, depthWrite: false }))),
    [arcs],
  );

  const nodePositions = useMemo(() => {
    const arr: number[] = [];
    for (const c of CITY_NODES) {
      const v = latLonToVec3(c.lat, c.lon, RADIUS * 1.02);
      arr.push(v.x, v.y, v.z);
    }
    return new Float32Array(arr);
  }, []);

  const particlePositions = useMemo(() => {
    const count = quality === 'low' ? 90 : 220;
    const arr: number[] = [];
    for (let i = 0; i < count; i++) {
      const r = 1.12 + Math.random() * 0.55;
      const theta = Math.random() * Math.PI * 2;
      const phi = Math.acos(2 * Math.random() - 1);
      arr.push(r * Math.sin(phi) * Math.cos(theta), r * Math.cos(phi), r * Math.sin(phi) * Math.sin(theta));
    }
    return new Float32Array(arr);
  }, [quality]);

  const starPositions = useMemo(() => {
    const count = quality === 'high' ? 700 : quality === 'medium' ? 400 : 0;
    const arr = new Float32Array(count * 3);
    for (let i = 0; i < count; i++) {
      const r = 9 + Math.random() * 8;
      const theta = Math.random() * Math.PI * 2;
      const phi = Math.acos(2 * Math.random() - 1);
      arr[i * 3] = r * Math.sin(phi) * Math.cos(theta);
      arr[i * 3 + 1] = r * Math.cos(phi);
      arr[i * 3 + 2] = r * Math.sin(phi) * Math.sin(theta);
    }
    return arr;
  }, [quality]);

  // ---- pointer interaction ----
  useEffect(() => {
    const el = gl.domElement;
    let lastX = 0;
    let lastY = 0;
    const down = (e: PointerEvent) => {
      controls.current.dragging = true;
      lastX = e.clientX;
      lastY = e.clientY;
      try { el.setPointerCapture(e.pointerId); } catch { /* ignore */ }
    };
    const move = (e: PointerEvent) => {
      if (!controls.current.dragging) return;
      const dx = e.clientX - lastX;
      const dy = e.clientY - lastY;
      lastX = e.clientX;
      lastY = e.clientY;
      controls.current.rotY += dx * 0.006;
      controls.current.rotX = clamp(controls.current.rotX + dy * 0.004, -1.05, 1.05);
      controls.current.velY = dx * 0.32;
      controls.current.velX = dy * 0.18;
    };
    const up = (e: PointerEvent) => {
      controls.current.dragging = false;
      try { el.releasePointerCapture(e.pointerId); } catch { /* ignore */ }
    };
    const wheel = (e: WheelEvent) => {
      e.preventDefault();
      controls.current.dist = clamp(controls.current.dist + e.deltaY * 0.0016, 2.25, 5.2);
    };
    el.addEventListener('pointerdown', down);
    el.addEventListener('pointermove', move);
    el.addEventListener('pointerup', up);
    el.addEventListener('pointercancel', up);
    el.addEventListener('wheel', wheel, { passive: false });
    return () => {
      el.removeEventListener('pointerdown', down);
      el.removeEventListener('pointermove', move);
      el.removeEventListener('pointerup', up);
      el.removeEventListener('pointercancel', up);
      el.removeEventListener('wheel', wheel);
    };
  }, [controls, gl]);

  // ---- animation ----
  useFrame((state, delta) => {
    const dt = Math.min(0.05, delta);
    const c = controls.current;
    const st = stateRef.current;
    const level = audioBus.getFrequencyData().length ? audioBus.level : 0;
    const activeAudio = st === 'listening' || st === 'speaking' ? level : 0;

    // Inertial rotation + idle auto-rotation.
    const autoSpeed = reducedMotion ? 0 : 0.075;
    if (!c.dragging) {
      c.rotY += (autoSpeed + c.velY) * dt;
      c.rotX = clamp(c.rotX + c.velX * dt, -1.05, 1.05);
      c.velY *= 0.95;
      c.velX *= 0.95;
    }
    if (globeRef.current) {
      globeRef.current.rotation.y = c.rotY;
      globeRef.current.rotation.x = c.rotX;
    }

    // Camera zoom.
    camera.position.z += (c.dist - camera.position.z) * Math.min(1, dt * 6);
    camera.lookAt(0, 0, 0);

    // Rings speed and audio reactivity.
    const targetSpeed = st === 'thinking' ? 4.2 : st === 'speaking' ? 2.2 + activeAudio * 4 : st === 'listening' ? 1.6 + activeAudio * 3 : st === 'error' ? 0.4 : 1;
    speedRef.current += (targetSpeed - speedRef.current) * Math.min(1, dt * 3);
    if (ringsRef.current) {
      ringsRef.current.children.forEach((child, i) => {
        const def = RING_DEFS[i];
        if (!def) return;
        child.rotation.z += def.speed * speedRef.current * dt * 2.2;
        const s = 1 + activeAudio * 0.07 + Math.sin(state.clock.elapsedTime * 1.3 + i) * 0.004;
        child.scale.setScalar(s);
      });
    }
    if (scanRef.current) {
      scanRef.current.visible = st === 'thinking';
      scanRef.current.rotation.z += dt * 1.8;
      scanRef.current.rotation.x = Math.PI / 2 + Math.sin(state.clock.elapsedTime * 0.7) * 0.25;
      const mat = scanRef.current.material as THREE.MeshBasicMaterial;
      mat.opacity = 0.35 + Math.sin(state.clock.elapsedTime * 6) * 0.2;
    }
    if (particlesRef.current) {
      particlesRef.current.rotation.y += dt * 0.04 * speedRef.current;
      particlesRef.current.rotation.x += dt * 0.012;
    }

    // Earth points brightness / colour.
    if (pointsMat.current) {
      const baseSize = quality === 'low' ? 0.021 : quality === 'medium' ? 0.017 : 0.015;
      pointsMat.current.size = baseSize * (1 + activeAudio * 0.45);
      if (st === 'error') {
        pointsMat.current.color.set('#FFB547');
      } else if (st === 'thinking') {
        pointsMat.current.color.set('#7FF8FF');
      } else {
        pointsMat.current.color.set('#00F0FF');
      }
      pointsMat.current.opacity = 0.88 + activeAudio * 0.12;
    }

    // Atmosphere glow.
    const targetGlow = st === 'error' ? 0.55 : st === 'thinking' ? 0.95 : 0.62 + activeAudio * 0.75 + (st === 'speaking' ? 0.12 : 0);
    opacityRef.current += (targetGlow - opacityRef.current) * Math.min(1, dt * 4);

    // Travelling pulses along arcs.
    arcs.forEach((arc, i) => {
      const mesh = pulseMeshes.current[i];
      if (!mesh) return;
      const speed = (st === 'thinking' ? 0.34 : 0.16) + (i % 5) * 0.015;
      const t = (state.clock.elapsedTime * speed + i * 0.173) % 1;
      arc.curve.getPoint(t, mesh.position);
      const scale = 0.016 + (activeAudio * 0.02);
      mesh.scale.setScalar(scale);
    });
  });

  const ringColor = aiState === 'error' ? '#FFB547' : '#00F0FF';

  return (
    <>
      <color attach="background" args={['#030B16']} />
      <ambientLight intensity={0.9} />
      <pointLight position={[3, 2, 3]} intensity={40} color="#00F0FF" />
      <fog attach="fog" args={['#030B16', 6, 16]} />

      {starPositions.length > 0 && (
        <points>
          <bufferGeometry>
            <bufferAttribute attach="attributes-position" args={[starPositions, 3]} />
          </bufferGeometry>
          <pointsMaterial color="#9fe8ff" size={0.035} sizeAttenuation transparent opacity={0.55} depthWrite={false} />
        </points>
      )}

      {/* Globe group: rotates with drag and auto-rotation */}
      <group ref={globeRef}>
        <mesh>
          <sphereGeometry args={[RADIUS * 0.994, 48, 48]} />
          <meshBasicMaterial color="#041222" transparent opacity={0.92} />
        </mesh>
        <points>
          <bufferGeometry>
            <bufferAttribute attach="attributes-position" args={[pointPositions, 3]} />
          </bufferGeometry>
          <pointsMaterial ref={pointsMat} color="#00F0FF" size={0.015} sizeAttenuation transparent opacity={0.95} blending={THREE.AdditiveBlending} depthWrite={false} />
        </points>
        <lineSegments geometry={gridGeometry}>
          <lineBasicMaterial color="#00F0FF" transparent opacity={0.1} depthWrite={false} />
        </lineSegments>
        <points>
          <bufferGeometry>
            <bufferAttribute attach="attributes-position" args={[nodePositions, 3]} />
          </bufferGeometry>
          <pointsMaterial color="#5FF7FF" size={0.04} sizeAttenuation transparent opacity={0.95} blending={THREE.AdditiveBlending} depthWrite={false} />
        </points>
        {arcLines.map((line, i) => (
          <primitive key={`arc-${i}`} object={line} />
        ))}
        {arcs.map((_, i) => (
          <mesh key={`pulse-${i}`} ref={(m) => { pulseMeshes.current[i] = m; }}>
            <sphereGeometry args={[1, 8, 8]} />
            <meshBasicMaterial color="#E4F7FF" transparent opacity={0.95} blending={THREE.AdditiveBlending} depthWrite={false} />
          </mesh>
        ))}
      </group>

      {/* Technical rings (independent of globe rotation) */}
      <group ref={ringsRef}>
        {RING_DEFS.map((def, i) => (
          <mesh key={i} rotation={def.rot}>
            <torusGeometry args={[def.r, def.tube, 6, 160]} />
            <meshBasicMaterial color={ringColor} transparent opacity={def.opacity} blending={THREE.AdditiveBlending} depthWrite={false} />
          </mesh>
        ))}
        <mesh ref={scanRef} visible={false}>
          <torusGeometry args={[1.001, 0.007, 6, 96]} />
          <meshBasicMaterial color="#5FF7FF" transparent opacity={0.4} blending={THREE.AdditiveBlending} depthWrite={false} />
        </mesh>
      </group>

      <group ref={particlesRef}>
        <points>
          <bufferGeometry>
            <bufferAttribute attach="attributes-position" args={[particlePositions, 3]} />
          </bufferGeometry>
          <pointsMaterial color="#87E9FF" size={0.012} sizeAttenuation transparent opacity={0.6} blending={THREE.AdditiveBlending} depthWrite={false} />
        </points>
      </group>

      <Atmosphere color={aiState === 'error' ? '#FFB547' : '#00C8FF'} opacityRef={opacityRef} />
    </>
  );
}

export default function HolographicEarth({ className = '' }: { className?: string }) {
  const controls = useRef<GlobeControls>({
    rotY: 0.55, rotX: 0.18, dist: 3.55, velY: 0, velX: 0, dragging: false,
    reset() {
      this.rotY = 0.55;
      this.rotX = 0.18;
      this.dist = 3.55;
      this.velX = 0;
      this.velY = 0;
    },
  });
  const aiState = useJarvis((s) => s.assistantState);
  const quality = useJarvis((s) => (s.settings.appearance.performance_mode ? 'low' : s.settings.appearance.globe_quality));
  const reducedMotion = useJarvis((s) => s.settings.appearance.reduced_motion);

  // Webcam gestures rotate and zoom the globe.
  useEffect(() => {
    return useJarvis.subscribe((state, prev) => {
      if (state.lastGesture === prev.lastGesture || !state.lastGesture) return;
      const g = state.lastGesture;
      if (g.action === 'rotate') {
        controls.current.rotY += (g.dx || 0) * 5.5;
        controls.current.rotX = clamp(controls.current.rotX + (g.dy || 0) * 4.0, -1.05, 1.05);
        controls.current.velY = (g.dx || 0) * 12;
      } else if (g.action === 'zoom_in' || g.action === 'zoom_out') {
        const factor = g.factor || (g.action === 'zoom_in' ? 1.08 : 0.93);
        controls.current.dist = clamp(controls.current.dist / factor, 2.25, 5.2);
      }
    });
  }, []);

  return (
    <div className={`relative h-full w-full ${className}`}>
      <Canvas
        camera={{ position: [0, 0, 3.55], fov: 42, near: 0.1, far: 60 }}
        dpr={quality === 'high' ? [1, 2] : quality === 'medium' ? [1, 1.5] : [1, 1]}
        gl={{ antialias: quality !== 'low', alpha: false, powerPreference: 'high-performance' }}
        style={{ touchAction: 'none' }}
      >
        <Scene controls={controls} aiState={aiState} quality={quality} reducedMotion={reducedMotion} />
      </Canvas>
      <button
        type="button"
        onClick={() => controls.current.reset()}
        className="btn-ghost absolute right-3 top-3 z-10 !bg-navy/70 !px-2.5 !py-1.5 !text-[0.66rem] backdrop-blur"
        title="Reset globe orientation and zoom"
      >
        <RotateCcw size={12} /> Reset
      </button>
    </div>
  );
}
