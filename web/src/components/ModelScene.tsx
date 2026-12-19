import { useEffect, useMemo, useRef } from "react";
import { Canvas, useThree } from "@react-three/fiber";
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { toCreasedNormals } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import type { Mesh, Vec3 } from "../mesh";
import { useSceneColors, type SceneColors } from "../useSceneColors";

// The scene uses the printer's axes: millimetres, Z up, the bed in the XY plane.
const GRID_STEP_MM = 10;
const CREASE_ANGLE = Math.PI / 6; // edges sharper than 30° stay sharp, the rest is smoothed

function Model({ mesh, color }: { mesh: Mesh; color: string }) {
  const geometry = useMemo(() => {
    const raw = new THREE.BufferGeometry();
    raw.setAttribute("position", new THREE.BufferAttribute(mesh.positions, 3));
    raw.setIndex(new THREE.BufferAttribute(mesh.indices, 1));
    const smooth = toCreasedNormals(raw, CREASE_ANGLE);
    raw.dispose();
    return smooth;
  }, [mesh]);
  useEffect(() => () => geometry.dispose(), [geometry]);

  // Like a slicer, put the model in the middle of the bed.
  const x = -(mesh.min[0] + mesh.max[0]) / 2;
  const y = -(mesh.min[1] + mesh.max[1]) / 2;
  return (
    <mesh geometry={geometry} position={[x, y, 0]}>
      <meshStandardMaterial color={color} roughness={0.55} metalness={0.05} />
    </mesh>
  );
}

/** The bed: grid lines every 10 mm on Z = 0 and the outline of the full build volume. */
function Bed({ bed, colors }: { bed: Vec3; colors: SceneColors }) {
  const [bx, by, bz] = bed;
  const { grid, box } = useMemo(() => {
    const hx = bx / 2;
    const hy = by / 2;
    const points: number[] = [];
    for (let x = Math.ceil(-hx / GRID_STEP_MM) * GRID_STEP_MM; x <= hx; x += GRID_STEP_MM) points.push(x, -hy, 0, x, hy, 0);
    for (let y = Math.ceil(-hy / GRID_STEP_MM) * GRID_STEP_MM; y <= hy; y += GRID_STEP_MM) points.push(-hx, y, 0, hx, y, 0);
    const gridGeometry = new THREE.BufferGeometry();
    gridGeometry.setAttribute("position", new THREE.Float32BufferAttribute(points, 3));
    const solid = new THREE.BoxGeometry(bx, by, bz);
    const boxGeometry = new THREE.EdgesGeometry(solid);
    solid.dispose();
    return { grid: gridGeometry, box: boxGeometry };
  }, [bx, by, bz]);
  useEffect(
    () => () => {
      grid.dispose();
      box.dispose();
    },
    [grid, box],
  );

  return (
    <>
      {/* a hair below Z = 0 so the lines never flicker against the model's flat base */}
      <lineSegments geometry={grid} position={[0, 0, -0.1]}>
        <lineBasicMaterial color={colors.grid} />
      </lineSegments>
      <lineSegments geometry={box} position={[0, 0, bz / 2]}>
        <lineBasicMaterial color={colors.edge} transparent opacity={0.45} />
      </lineSegments>
    </>
  );
}

/**
 * Orbit with the mouse or touch; `resetKey` changing sends the camera back to its start.
 * The start view is sized to the print box, so a new box (another build volume) also starts a new view.
 */
function Controls({ bed, resetKey }: { bed: Vec3; resetKey: number }) {
  const { camera, gl, invalidate } = useThree();
  const controls = useRef<OrbitControls | null>(null);
  const [bx, by, bz] = bed;

  useEffect(() => {
    const reach = Math.max(bx, by, bz);
    const target = new THREE.Vector3(0, 0, bz * 0.4);
    camera.up.set(0, 0, 1); // must be set before the controls are made
    camera.position.set(reach * 0.944, -reach * 1.167, reach * 0.833);
    camera.lookAt(target);
    const c = new OrbitControls(camera, gl.domElement);
    c.target.copy(target);
    c.minDistance = 60;
    c.maxDistance = reach * 4;
    c.maxPolarAngle = Math.PI / 2 - 0.02; // stay above the bed
    c.update();
    c.saveState();
    const redraw = () => invalidate();
    c.addEventListener("change", redraw);
    controls.current = c;
    return () => {
      c.removeEventListener("change", redraw);
      c.dispose();
      controls.current = null;
    };
  }, [camera, gl, invalidate, bx, by, bz]);

  useEffect(() => {
    if (resetKey > 0) controls.current?.reset();
  }, [resetKey]);

  return null;
}

type Props = { mesh: Mesh; resetKey: number };

export default function ModelScene({ mesh, resetKey }: Props) {
  const colors = useSceneColors();
  return (
    // frameloop "demand": nothing is drawn until the model, colours or camera change
    <Canvas frameloop="demand" dpr={[1, 2]} camera={{ fov: 38, near: 1, far: 3000 }}>
      <ambientLight intensity={0.6} />
      <directionalLight position={[120, -160, 240]} intensity={1.7} />
      <directionalLight position={[-150, 120, 80]} intensity={0.5} />
      <Bed bed={mesh.bed} colors={colors} />
      <Model mesh={mesh} color={colors.model} />
      <Controls bed={mesh.bed} resetKey={resetKey} />
    </Canvas>
  );
}
