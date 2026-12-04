import React from 'react'
import NERVES_VIDEO from '../../assets/nerves.mp4'

export const BackgroundVideo: React.FC = () => (
  <div
    className="fixed inset-0 z-0 overflow-hidden pointer-events-none print:hidden select-none"
    aria-hidden="true"
  >
    <video
      autoPlay
      muted
      loop
      playsInline
      preload="auto"
      className="h-full w-full object-cover opacity-90 transition-opacity duration-500"
      src={NERVES_VIDEO}
    />
    {/* Dual-theme translucent scrim so nerves.mp4 stays clearly visible while keeping clinical typography sharp */}
    <div className="absolute inset-0 bg-[linear-gradient(180deg,rgba(224,242,254,0.48),rgba(240,249,255,0.62),rgba(248,250,252,0.75))] dark:bg-[linear-gradient(180deg,rgba(11,18,32,0.38),rgba(11,18,32,0.58),rgba(11,18,32,0.76))] transition-colors duration-500" />
  </div>
)

export default BackgroundVideo
