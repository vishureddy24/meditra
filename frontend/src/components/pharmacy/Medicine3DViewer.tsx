import React, { useState, useRef, Suspense } from 'react'
import { Canvas } from '@react-three/fiber'
import { OrbitControls, ContactShadows, Float } from '@react-three/drei'
import type { OrbitControls as OrbitControlsImpl } from 'three-stdlib'
import type { MedicationCatalogItem } from '@/types/pharmacy'
import { Medicine3DModel } from './Medicine3DModel'
import {
  RotateCcw,
  Eye,
  Layers,
  Sparkles,
  Maximize2,
  Info,
} from 'lucide-react'

interface Medicine3DViewerProps {
  item: MedicationCatalogItem
  height?: string
  className?: string
  allowFullscreen?: boolean
}

type AnglePreset = 'front' | 'back' | 'side' | 'isometric'

export const Medicine3DViewer: React.FC<Medicine3DViewerProps> = ({
  item,
  height = '420px',
  className = '',
  allowFullscreen = false,
}) => {
  const controlsRef = useRef<OrbitControlsImpl>(null)
  const [isSpinning, setIsSpinning] = useState(false)
  const [activePreset, setActivePreset] = useState<AnglePreset>('isometric')
  const [isFullscreen, setIsFullscreen] = useState(false)

  const handlePreset = (preset: AnglePreset) => {
    setActivePreset(preset)
    setIsSpinning(false)
    if (!controlsRef.current) return

    const controls = controlsRef.current
    if (preset === 'front') {
      controls.object.position.set(0, 0, 3.8)
    } else if (preset === 'back') {
      controls.object.position.set(0, 0, -3.8)
    } else if (preset === 'side') {
      controls.object.position.set(3.6, 0.4, 0.2)
    } else if (preset === 'isometric') {
      controls.object.position.set(2.2, 1.4, 3.2)
    }
    controls.target.set(0, 0, 0)
    controls.update()
  }

  const toggleSpin = () => {
    setIsSpinning(!isSpinning)
  }

  const containerClasses = isFullscreen
    ? 'fixed inset-0 z-50 bg-slate-950 flex flex-col p-6'
    : `relative w-full rounded-2xl overflow-hidden bg-gradient-to-b from-slate-900 to-slate-950 border border-slate-800 shadow-xl ${className}`

  return (
    <div className={containerClasses} style={isFullscreen ? { height: '100vh' } : { height }}>
      {/* Top Overlay Badge & Preset Controls */}
      <div className="absolute top-3 left-3 right-3 z-10 flex flex-wrap items-center justify-between gap-2 pointer-events-none">
        <div className="flex items-center gap-2 bg-slate-900/85 backdrop-blur-md px-3 py-1.5 rounded-xl border border-slate-700/60 pointer-events-auto">
          <span
            className="w-2.5 h-2.5 rounded-full animate-pulse"
            style={{ backgroundColor: item.package_theme_color || '#3B82F6' }}
          />
          <span className="text-xs font-semibold text-slate-200">
            3D Studio: {item.dosage_form.replace('_', ' ').toUpperCase()}
          </span>
          <span className="text-[10px] uppercase font-mono px-1.5 py-0.5 rounded bg-slate-800 text-slate-400 border border-slate-700">
            {item.requires_prescription ? 'Rx' : 'OTC'}
          </span>
        </div>

        <div className="flex items-center gap-1.5 bg-slate-900/85 backdrop-blur-md p-1 rounded-xl border border-slate-700/60 pointer-events-auto">
          <button
            type="button"
            onClick={() => handlePreset('front')}
            className={`px-2.5 py-1 text-xs rounded-lg transition-colors flex items-center gap-1 ${
              activePreset === 'front' && !isSpinning
                ? 'bg-blue-600 text-white font-medium shadow-sm'
                : 'text-slate-300 hover:text-white hover:bg-slate-800'
            }`}
            title="Front Pack View"
          >
            <Eye className="w-3.5 h-3.5" />
            <span>Front</span>
          </button>

          <button
            type="button"
            onClick={() => handlePreset('back')}
            className={`px-2.5 py-1 text-xs rounded-lg transition-colors flex items-center gap-1 ${
              activePreset === 'back' && !isSpinning
                ? 'bg-blue-600 text-white font-medium shadow-sm'
                : 'text-slate-300 hover:text-white hover:bg-slate-800'
            }`}
            title="Back Formulation View"
          >
            <Layers className="w-3.5 h-3.5" />
            <span>Back</span>
          </button>

          <button
            type="button"
            onClick={() => handlePreset('side')}
            className={`px-2.5 py-1 text-xs rounded-lg transition-colors flex items-center gap-1 ${
              activePreset === 'side' && !isSpinning
                ? 'bg-blue-600 text-white font-medium shadow-sm'
                : 'text-slate-300 hover:text-white hover:bg-slate-800'
            }`}
            title="Side / Batch View"
          >
            <span>Side</span>
          </button>

          <button
            type="button"
            onClick={toggleSpin}
            className={`px-2.5 py-1 text-xs rounded-lg transition-colors flex items-center gap-1 ${
              isSpinning
                ? 'bg-emerald-600 text-white font-medium shadow-sm animate-pulse'
                : 'text-slate-300 hover:text-white hover:bg-slate-800'
            }`}
            title="Continuous 360 Spin"
          >
            <Sparkles className="w-3.5 h-3.5" />
            <span>360°</span>
          </button>

          <button
            type="button"
            onClick={() => handlePreset('isometric')}
            className="p-1 text-slate-400 hover:text-white hover:bg-slate-800 rounded-lg transition-colors"
            title="Reset Perspective"
          >
            <RotateCcw className="w-3.5 h-3.5" />
          </button>

          {allowFullscreen && (
            <button
              type="button"
              onClick={() => setIsFullscreen(!isFullscreen)}
              className="p-1 text-slate-400 hover:text-white hover:bg-slate-800 rounded-lg transition-colors ml-0.5"
              title={isFullscreen ? 'Exit Fullscreen' : 'Fullscreen 3D Studio'}
            >
              <Maximize2 className="w-3.5 h-3.5" />
            </button>
          )}
        </div>
      </div>

      {/* R3F 3D Canvas */}
      <Suspense
        fallback={
          <div className="w-full h-full flex flex-col items-center justify-center text-slate-400 gap-2">
            <div className="w-8 h-8 border-2 border-blue-500 border-t-transparent rounded-full animate-spin" />
            <p className="text-xs">Generating high-DPI 3D packaging...</p>
          </div>
        }
      >
        <Canvas
          shadows
          camera={{ position: [2.2, 1.4, 3.2], fov: 45 }}
          className="w-full h-full cursor-grab active:cursor-grabbing"
        >
          {/* Studio Lighting */}
          <ambientLight intensity={0.7} />
          <directionalLight
            position={[5, 8, 6]}
            intensity={1.2}
            castShadow
            shadow-mapSize-width={1024}
            shadow-mapSize-height={1024}
          />
          <directionalLight position={[-6, -4, -4]} intensity={0.4} color="#60A5FA" />
          <pointLight position={[0, -2, 2]} intensity={0.3} color="#FFFFFF" />

          {/* Interactive Float & Model */}
          <Float speed={1.5} rotationIntensity={0.2} floatIntensity={0.3}>
            <Medicine3DModel item={item} isSpinning={isSpinning} />
          </Float>

          {/* Contact Shadow on floor */}
          <ContactShadows
            position={[0, -1.3, 0]}
            opacity={0.65}
            scale={6}
            blur={2}
            far={4}
          />

          <OrbitControls
            ref={controlsRef}
            enablePan={false}
            enableZoom={true}
            minDistance={1.8}
            maxDistance={5.5}
            maxPolarAngle={Math.PI * 0.8}
            minPolarAngle={Math.PI * 0.1}
          />
        </Canvas>
      </Suspense>

      {/* Bottom Hint */}
      <div className="absolute bottom-2 left-3 right-3 z-10 flex items-center justify-between text-[11px] text-slate-400 pointer-events-none">
        <span className="flex items-center gap-1 bg-slate-900/70 backdrop-blur px-2 py-1 rounded-md border border-slate-800">
          <Info className="w-3 h-3 text-sky-400" />
          Click and drag to rotate • Scroll to zoom
        </span>
        <span className="bg-slate-900/70 backdrop-blur px-2 py-1 rounded-md border border-slate-800 font-mono text-[10px]">
          Batch 2026-MED
        </span>
      </div>
    </div>
  )
}
