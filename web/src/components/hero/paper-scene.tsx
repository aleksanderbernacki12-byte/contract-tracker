"use client";

import { Canvas, useThree } from "@react-three/fiber";
import { createRef, useEffect, useMemo, useRef, type RefObject } from "react";
import * as THREE from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import type { SceneFonts } from "./hero-environment";
import { PaperSheet } from "./paper-sheet";
import { SceneDirector } from "./scene-director";
import { Seal } from "./seal";
import { SCENE_COLORS, SHEETS } from "./sheets";
import { Stamp } from "./stamp";
import type { ScrollProgress } from "./use-scroll-progress";

type PaperSceneProps = {
  progressRef: RefObject<ScrollProgress>;
  overlayRef: RefObject<HTMLElement | null>;
  fonts: SceneFonts;
  animated: boolean;
  portrait: boolean;
  active: boolean;
};

function Lighting() {
  const { gl, scene, invalidate } = useThree();

  useEffect(() => {
    const generator = new THREE.PMREMGenerator(gl);
    const room = new RoomEnvironment();
    const environment = generator.fromScene(room, 0.04).texture;
    room.dispose();
    // eslint-disable-next-line react-hooks/immutability
    scene.environment = environment;
    scene.environmentIntensity = 0.7;
    invalidate();
    return () => {
      scene.environment = null;
      environment.dispose();
      generator.dispose();
    };
  }, [gl, scene, invalidate]);

  return (
    <>
      <directionalLight
        position={[3, 10, 4]}
        color="#fffaf0"
        intensity={1.6}
        castShadow
        shadow-mapSize={[2048, 2048]}
        shadow-camera-left={-8}
        shadow-camera-right={8}
        shadow-camera-top={8}
        shadow-camera-bottom={-8}
        shadow-radius={14}
        shadow-blurSamples={20}
        shadow-bias={-0.0004}
      />
      <mesh rotation-x={-Math.PI / 2} position-y={-1.1} receiveShadow>
        <planeGeometry args={[60, 60]} />
        <shadowMaterial opacity={0.11} />
      </mesh>
    </>
  );
}

export default function PaperScene({ progressRef, overlayRef, fonts, animated, portrait, active }: PaperSceneProps) {
  const sheetRefs = useMemo(() => SHEETS.map(() => createRef<THREE.Group>()), []);
  const anchorRefs = useMemo(() => SHEETS.map(() => createRef<THREE.Object3D>()), []);
  const sealRef = useRef<THREE.Mesh>(null);
  const topIndex = SHEETS.length - 1;
  const frameloop = !active ? "never" : animated ? "always" : "demand";

  return (
    <Canvas
      shadows={portrait ? "percentage" : "variance"}
      dpr={portrait ? [1, 1.5] : [1, 2]}
      camera={{ fov: 34, near: 0.1, far: 100, position: [0, 8.6, 7.6] }}
      frameloop={frameloop}
      onCreated={({ gl }) => {
        gl.toneMapping = THREE.NeutralToneMapping;
      }}
    >
      <color attach="background" args={[SCENE_COLORS.paper]} />
      <SceneDirector progressRef={progressRef} overlayRef={overlayRef} anchorRefs={anchorRefs} animated={animated} portrait={portrait} />
      <Lighting />
      {SHEETS.map((sheet, index) => (
        <PaperSheet
          key={sheet.title}
          definition={sheet}
          index={index}
          fonts={fonts}
          progressRef={progressRef}
          groupRef={sheetRefs[index]}
          anchorRef={anchorRefs[index]}
          portrait={portrait}
        >
          {index === topIndex && <Seal sansFont={fonts.sans} progressRef={progressRef} sealRef={sealRef} />}
        </PaperSheet>
      ))}
      <Stamp progressRef={progressRef} sealRef={sealRef} topSheetRef={sheetRefs[topIndex]} />
    </Canvas>
  );
}
