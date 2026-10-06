import { useFrame } from "@react-three/fiber";
import { useMemo, useRef, type RefObject } from "react";
import * as THREE from "three";
import { stampState } from "./scene-timeline";
import { SCENE_COLORS, SHEET_THICKNESS } from "./sheets";
import type { ScrollProgress } from "./use-scroll-progress";

type StampProps = {
  progressRef: RefObject<ScrollProgress>;
  sealRef: RefObject<THREE.Mesh | null>;
  topSheetRef: RefObject<THREE.Group | null>;
};

const LIFT_OFFSET = { x: 1.9, y: 1.1, z: -0.4 };
const PORTRAIT_LIFT_OFFSET = { x: 0.7, y: 2.4, z: -1.6 };

export function Stamp({ progressRef, sealRef, topSheetRef }: StampProps) {
  const groupRef = useRef<THREE.Group>(null);
  const sealPosition = useMemo(() => new THREE.Vector3(), []);

  useFrame(({ size }) => {
    const group = groupRef.current;
    const seal = sealRef.current;
    const topSheet = topSheetRef.current;
    if (!group || !seal || !topSheet) {
      return;
    }
    const { visible, descend, lift } = stampState(progressRef.current.current);
    seal.getWorldPosition(sealPosition);
    const surfaceY = topSheet.position.y + SHEET_THICKNESS / 2;
    group.visible = visible;
    const offset = size.width < size.height ? PORTRAIT_LIFT_OFFSET : LIFT_OFFSET;
    group.position.set(
      sealPosition.x + lift * offset.x,
      surfaceY + (1 - descend) * 6 + lift * offset.y,
      sealPosition.z + lift * offset.z,
    );
    group.rotation.y = -0.22 + (1 - descend) * 0.8;
  });

  return (
    <group ref={groupRef} visible={false}>
      <mesh castShadow position-y={0.08}>
        <cylinderGeometry args={[0.6, 0.6, 0.16, 64]} />
        <meshStandardMaterial color={SCENE_COLORS.seal} roughness={0.4} metalness={0.15} />
      </mesh>
      <mesh castShadow position-y={0.46}>
        <cylinderGeometry args={[0.17, 0.24, 0.6, 40]} />
        <meshStandardMaterial color={SCENE_COLORS.wood} roughness={0.5} />
      </mesh>
      <mesh castShadow position-y={0.9}>
        <sphereGeometry args={[0.27, 40, 20]} />
        <meshStandardMaterial color={SCENE_COLORS.wood} roughness={0.5} />
      </mesh>
    </group>
  );
}
