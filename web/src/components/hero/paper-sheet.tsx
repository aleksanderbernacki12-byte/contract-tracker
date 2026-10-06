import { useFrame } from "@react-three/fiber";
import { useEffect, useMemo, useRef, type ReactNode, type RefObject } from "react";
import * as THREE from "three";
import type { SceneFonts } from "./hero-environment";
import { highlightProgress, stackingProgress } from "./scene-timeline";
import { SCENE_COLORS, SHEET_DEPTH, SHEET_THICKNESS, SHEET_WIDTH, type SheetDefinition } from "./sheets";
import { createDocumentTexture, TEXTURE_HEIGHT, TEXTURE_MARGIN, TEXTURE_WIDTH } from "./textures";
import type { ScrollProgress } from "./use-scroll-progress";

type PaperSheetProps = {
  definition: SheetDefinition;
  index: number;
  fonts: SceneFonts;
  progressRef: RefObject<ScrollProgress>;
  groupRef: RefObject<THREE.Group | null>;
  anchorRef: RefObject<THREE.Object3D | null>;
  portrait: boolean;
  children?: ReactNode;
};

const lerp = THREE.MathUtils.lerp;
const toLocalX = (pixels: number) => -SHEET_WIDTH / 2 + (pixels / TEXTURE_WIDTH) * SHEET_WIDTH;
const toLocalY = (pixels: number) => (0.5 - pixels / TEXTURE_HEIGHT) * SHEET_DEPTH;

export function PaperSheet({ definition, index, fonts, progressRef, groupRef, anchorRef, portrait, children }: PaperSheetProps) {
  const highlightRef = useRef<THREE.Mesh>(null);
  const swayTimeRef = useRef(0);
  const sheetTexture = useMemo(() => createDocumentTexture(definition, fonts), [definition, fonts]);
  const materials = useMemo(() => {
    const side = new THREE.MeshStandardMaterial({ color: SCENE_COLORS.sheetSide, roughness: 0.95 });
    const face = new THREE.MeshStandardMaterial({ map: sheetTexture.texture, roughness: 0.92 });
    return [side, side, face, side, side, side];
  }, [sheetTexture]);
  const highlightGeometry = useMemo(() => new THREE.PlaneGeometry(1, 0.085).translate(0.5, 0, 0), []);

  useEffect(() => {
    return () => {
      sheetTexture.texture.dispose();
      new Set(materials).forEach((material) => material.dispose());
    };
  }, [sheetTexture, materials]);
  useEffect(() => () => highlightGeometry.dispose(), [highlightGeometry]);

  const startX = toLocalX(TEXTURE_MARGIN) - 0.03;
  const lineY = toLocalY(sheetTexture.highlightLineCenter);
  const fullWidth = (sheetTexture.highlightLineWidth / TEXTURE_WIDTH) * SHEET_WIDTH + 0.06;
  const anchorX = definition.tag.side === "left" ? startX : startX + fullWidth;

  useFrame((_, delta) => {
    const group = groupRef.current;
    const highlight = highlightRef.current;
    if (!group || !highlight) {
      return;
    }
    const progress = progressRef.current.current;
    const stacking = stackingProgress(progress);
    const sway = 1 - stacking;
    swayTimeRef.current += delta;
    const time = swayTimeRef.current;
    const { stack, phase } = definition;
    const fan = portrait ? definition.portraitFan : definition.fan;
    group.position.set(
      lerp(fan.x, stack.x, stacking),
      lerp(fan.y, stack.y, stacking) + Math.sin(time * 0.8 + phase) * 0.06 * sway,
      lerp(fan.z, stack.z, stacking),
    );
    group.rotation.set(
      Math.sin(time * 0.6 + phase) * 0.03 * sway,
      lerp(fan.rotationY, stack.rotationY, stacking),
      Math.cos(time * 0.7 + phase) * 0.025 * sway,
    );
    highlight.scale.x = Math.max(0.0001, fullWidth * highlightProgress(progress, index));
  });

  return (
    <group ref={groupRef}>
      <mesh material={materials} castShadow receiveShadow>
        <boxGeometry args={[SHEET_WIDTH, SHEET_THICKNESS, SHEET_DEPTH]} />
      </mesh>
      <group rotation-x={-Math.PI / 2} position-y={SHEET_THICKNESS / 2 + 0.0015}>
        <mesh ref={highlightRef} geometry={highlightGeometry} position={[startX, lineY, 0.001]} scale-x={0.0001}>
          <meshBasicMaterial color={SCENE_COLORS.highlight} transparent opacity={0.75} depthWrite={false} toneMapped={false} />
        </mesh>
        <object3D ref={anchorRef} position={[anchorX, lineY, 0]} />
        {children}
      </group>
    </group>
  );
}
