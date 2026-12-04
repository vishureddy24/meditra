import { motion } from 'framer-motion'

const LoadingScreen = () => {
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-navy-900">
      <div className="flex flex-col items-center gap-6">
        {/* Logo mark */}
        <motion.div
          initial={{ scale: 0.8, opacity: 0 }}
          animate={{ scale: 1, opacity: 1 }}
          transition={{ duration: 0.4, ease: 'easeOut' }}
          className="relative flex h-16 w-16 items-center justify-center rounded-2xl bg-gradient-to-br from-meditra-500 to-cyan-400 shadow-lg shadow-meditra-500/30"
        >
          <svg viewBox="0 0 32 32" fill="none" className="h-9 w-9">
            <path
              d="M16 5L23 12V20H16L9 20V12L16 5Z"
              fill="white"
              opacity="0.9"
            />
            <path
              d="M12 14H20M16 10V18"
              stroke="white"
              strokeWidth="2.5"
              strokeLinecap="round"
            />
          </svg>
        </motion.div>

        {/* Brand name */}
        <motion.p
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.2, duration: 0.4 }}
          className="text-lg font-semibold tracking-tight text-white"
        >
          MediTra <span className="text-meditra-400">AI</span>
        </motion.p>

        {/* Spinner */}
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 0.3 }}
          className="flex gap-1.5"
        >
          {[0, 1, 2].map((i) => (
            <motion.span
              key={i}
              animate={{ opacity: [0.3, 1, 0.3], scale: [0.8, 1, 0.8] }}
              transition={{
                duration: 1.2,
                repeat: Infinity,
                delay: i * 0.2,
                ease: 'easeInOut',
              }}
              className="h-2 w-2 rounded-full bg-meditra-400"
            />
          ))}
        </motion.div>
      </div>
    </div>
  )
}

export default LoadingScreen
