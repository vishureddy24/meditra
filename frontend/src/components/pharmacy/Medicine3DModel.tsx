import React, { useMemo, useRef } from 'react'
import * as THREE from 'three'
import { useFrame } from '@react-three/fiber'
import type { MedicationCatalogItem } from '@/types/pharmacy'
import {
  generateBoxFrontTexture,
  generateBoxBackTexture,
  generateBottleLabelTexture,
  generateBlisterFoilTexture,
} from './medicineTextureGenerator'

interface Medicine3DModelProps {
  item: MedicationCatalogItem
  isSpinning?: boolean
}

export const Medicine3DModel: React.FC<Medicine3DModelProps> = ({ item, isSpinning = false }) => {
  const groupRef = useRef<THREE.Group>(null)

  // Gentle idle rotation or active 360 spin
  useFrame((_, delta) => {
    if (groupRef.current) {
      if (isSpinning) {
        groupRef.current.rotation.y += delta * 1.2
      }
    }
  })

  // Textures memoized per item
  const { frontTex, backTex, bottleTex, blisterTex } = useMemo(() => {
    return {
      frontTex: generateBoxFrontTexture(item),
      backTex: generateBoxBackTexture(item),
      bottleTex: generateBottleLabelTexture(item),
      blisterTex: generateBlisterFoilTexture(item),
    }
  }, [item])

  const themeColor = item.package_theme_color || '#2563EB'
  const accentColor = item.accent_color || '#0284C7'

  // Render model based on dosage_form
  if (item.dosage_form === 'capsule_bottle') {
    return (
      <group ref={groupRef} position={[0, -0.6, 0]}>
        {/* Main Bottle Body */}
        <mesh position={[0, 0.9, 0]} castShadow receiveShadow>
          <cylinderGeometry args={[0.75, 0.75, 1.8, 48]} />
          <meshStandardMaterial
            map={bottleTex}
            roughness={0.25}
            metalness={0.1}
          />
        </mesh>

        {/* Bottle Shoulder */}
        <mesh position={[0, 1.9, 0]} castShadow>
          <cylinderGeometry args={[0.5, 0.75, 0.2, 48]} />
          <meshStandardMaterial color="#FFFFFF" roughness={0.3} />
        </mesh>

        {/* Bottle Neck */}
        <mesh position={[0, 2.05, 0]} castShadow>
          <cylinderGeometry args={[0.48, 0.48, 0.15, 32]} />
          <meshStandardMaterial color="#E2E8F0" roughness={0.4} />
        </mesh>

        {/* Child-Resistant Cap */}
        <mesh position={[0, 2.25, 0]} castShadow>
          <cylinderGeometry args={[0.55, 0.55, 0.35, 48]} />
          <meshStandardMaterial color="#F8FAFC" roughness={0.3} metalness={0.05} />
        </mesh>

        {/* Cap Top Ridge detail */}
        <mesh position={[0, 2.43, 0]}>
          <cylinderGeometry args={[0.53, 0.53, 0.03, 32]} />
          <meshStandardMaterial color={themeColor} roughness={0.2} />
        </mesh>

        {/* Floating Capsule Accessory next to bottle */}
        <group position={[1.2, 0.2, 0.3]} rotation={[0.4, 0.6, 0.8]}>
          {/* Top half of capsule */}
          <mesh position={[0, 0.2, 0]} castShadow>
            <cylinderGeometry args={[0.15, 0.15, 0.25, 32]} />
            <meshStandardMaterial color={themeColor} roughness={0.1} metalness={0.1} />
          </mesh>
          <mesh position={[0, 0.325, 0]} castShadow>
            <sphereGeometry args={[0.15, 32, 16, 0, Math.PI * 2, 0, Math.PI / 2]} />
            <meshStandardMaterial color={themeColor} roughness={0.1} />
          </mesh>

          {/* Bottom half of capsule */}
          <mesh position={[0, -0.05, 0]} castShadow>
            <cylinderGeometry args={[0.15, 0.15, 0.25, 32]} />
            <meshStandardMaterial color="#FFFFFF" roughness={0.15} />
          </mesh>
          <mesh position={[0, -0.175, 0]} rotation={[Math.PI, 0, 0]} castShadow>
            <sphereGeometry args={[0.15, 32, 16, 0, Math.PI * 2, 0, Math.PI / 2]} />
            <meshStandardMaterial color="#FFFFFF" roughness={0.15} />
          </mesh>
        </group>
      </group>
    )
  }

  if (item.dosage_form === 'blister_strip') {
    return (
      <group ref={groupRef} position={[0, 0, 0]} rotation={[0.4, 0.3, 0]}>
        {/* Aluminum backing foil */}
        <mesh castShadow receiveShadow>
          <boxGeometry args={[2.5, 1.4, 0.02]} />
          <meshStandardMaterial
            map={blisterTex}
            metalness={0.85}
            roughness={0.3}
          />
        </mesh>

        {/* Thermoformed Blister Pockets (2 rows x 5 columns) */}
        {[-1.0, -0.5, 0, 0.5, 1.0].map((x, colIdx) =>
          [-0.35, 0.35].map((y, rowIdx) => (
            <group key={`${colIdx}-${rowIdx}`} position={[x, y, 0.05]}>
              {/* Pill inside pocket */}
              <mesh position={[0, 0, 0.04]} castShadow>
                <cylinderGeometry args={[0.16, 0.16, 0.08, 24]} />
                <meshStandardMaterial
                  color={rowIdx % 2 === 0 ? themeColor : accentColor}
                  roughness={0.2}
                />
              </mesh>
              {/* Clear blister dome */}
              <mesh position={[0, 0, 0.06]}>
                <sphereGeometry args={[0.2, 24, 16, 0, Math.PI * 2, 0, Math.PI / 2]} />
                <meshPhysicalMaterial
                  transparent
                  opacity={0.35}
                  roughness={0.1}
                  transmission={0.8}
                  thickness={0.05}
                  color="#FFFFFF"
                />
              </mesh>
            </group>
          )),
        )}
      </group>
    )
  }

  if (item.dosage_form === 'inhaler') {
    return (
      <group ref={groupRef} position={[0, -0.4, 0]}>
        {/* Vertical plastic casing */}
        <mesh position={[0, 0.7, 0]} castShadow receiveShadow>
          <cylinderGeometry args={[0.5, 0.5, 1.6, 32]} />
          <meshStandardMaterial color={themeColor} roughness={0.3} />
        </mesh>

        {/* Angled Mouthpiece extending forward */}
        <mesh position={[0, 0.1, 0.65]} rotation={[-Math.PI / 2, 0, 0]} castShadow>
          <cylinderGeometry args={[0.38, 0.44, 0.8, 32]} />
          <meshStandardMaterial color={themeColor} roughness={0.3} />
        </mesh>

        {/* Removable Mouthpiece Cap */}
        <mesh position={[0, 0.1, 1.1]} rotation={[-Math.PI / 2, 0, 0]} castShadow>
          <cylinderGeometry args={[0.42, 0.42, 0.25, 32]} />
          <meshStandardMaterial color="#FFFFFF" roughness={0.4} />
        </mesh>

        {/* Aerosol Metal Canister top */}
        <mesh position={[0, 1.6, 0]} castShadow>
          <cylinderGeometry args={[0.42, 0.42, 0.6, 32]} />
          <meshStandardMaterial color="#CBD5E1" metalness={0.8} roughness={0.25} />
        </mesh>

        {/* Dose counter button */}
        <mesh position={[0, 1.95, 0]}>
          <cylinderGeometry args={[0.35, 0.35, 0.1, 32]} />
          <meshStandardMaterial color="#DC2626" roughness={0.3} />
        </mesh>
      </group>
    )
  }

  // Default: 'tablet_box'
  const sideMat = useMemo(
    () =>
      new THREE.MeshStandardMaterial({
        color: '#F8FAFC',
        roughness: 0.3,
      }),
    [],
  )

  const topBottomMat = useMemo(
    () =>
      new THREE.MeshStandardMaterial({
        color: themeColor,
        roughness: 0.25,
      }),
    [themeColor],
  )

  const materials = useMemo(() => {
    return [
      sideMat, // +X right
      sideMat, // -X left
      topBottomMat, // +Y top
      topBottomMat, // -Y bottom
      new THREE.MeshStandardMaterial({ map: frontTex, roughness: 0.2 }), // +Z front
      new THREE.MeshStandardMaterial({ map: backTex, roughness: 0.25 }), // -Z back
    ]
  }, [frontTex, backTex, sideMat, topBottomMat])

  return (
    <group ref={groupRef}>
      <mesh
        castShadow
        receiveShadow
        material={materials}
      >
        <boxGeometry args={[2.4, 1.6, 0.7]} />
      </mesh>
    </group>
  )
}
