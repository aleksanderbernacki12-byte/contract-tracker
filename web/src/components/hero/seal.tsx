import { useFrame } from "@react-three/fiber";
import { useEffect, useMemo, useRef, type RefObject } from "react";
import * as THREE from "three";
import { sealOpacity } from "./scene-timeline";
import { SCENE_COLORS } from "./sheets";
import { createSealTexture } from "./textures";
import type { ScrollProgress } from "./use-scroll-progress";

type SealProps = {
  sansFont: string;
  progressRef: RefObject<ScrollProgress>;
  sealRef: RefObject<THREE.Mesh | null>;
};

export function Seal({ sansFont, progressRef, sealRef }: SealProps) {
  const materialRef = useRef<THREE.MeshBasicMaterial>(null);
  const texture = useMemo(() => createSealTexture(SCENE_COLORS.seal, sansFont), [sansFont]);
  useEffect(() => () => texture.dispose(), [texture]);

  useFrame(() => {
    const seal = sealRef.current;
    const material = materialRef.current;
    if (!seal || !material) {
      return;
    }
    const pressed = sealOpacity(progressRef.current.current);
    material.opacity = pressed * 0.92;
    seal.scale.setScalar(THREE.MathUtils.lerp(1.08, 1, pressed));
  });

  return (
    <mesh ref={sealRef} position={[0.42, -0.95, 0.002]} rotation-z={-0.22}>
      <planeGeometry args={[1.15, 1.15]} />
      <meshBasicMaterial ref={materialRef} map={texture} transparent opacity={0} depthWrite={false} toneMapped={false} />
    </mesh>
  );
}
