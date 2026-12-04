import React from 'react'
import { Link } from 'react-router-dom'

export interface BrandLogoProps {
  /**
   * 'full': The complete illustrated mark with typography
   * 'mark': Just the clipboard + stethoscope + neural net icon
   * 'horizontal': Mark icon with styled HTML typography beside it
   */
  variant?: 'full' | 'mark' | 'horizontal'
  size?: 'xs' | 'sm' | 'md' | 'lg' | 'xl' | 'hero'
  showTagline?: boolean
  forceTheme?: 'dark' | 'light'
  linkTo?: string | null
  className?: string
  alt?: string
}

export const BrandLogo: React.FC<BrandLogoProps> = ({
  variant = 'horizontal',
  size = 'md',
  showTagline = false,
  forceTheme,
  linkTo = '/',
  className = '',
  alt = 'MediTra AI - Clinical Intelligence Platform',
}) => {
  // Size mapping for mark icon
  const markSizeMap = {
    xs: 'h-6 w-6',
    sm: 'h-8 w-8',
    md: 'h-9 w-9',
    lg: 'h-11 w-11',
    xl: 'h-14 w-14',
    hero: 'h-20 w-20',
  }

  // Size mapping for full logo image
  const fullSizeMap = {
    xs: 'h-8',
    sm: 'h-10',
    md: 'h-12',
    lg: 'h-16',
    xl: 'h-24',
    hero: 'h-32 sm:h-40',
  }

  const markHeight = markSizeMap[size] || markSizeMap.md
  const fullHeight = fullSizeMap[size] || fullSizeMap.md

  const content = (() => {
    if (variant === 'full') {
      if (forceTheme === 'dark') {
        return (
          <div className={`relative inline-flex items-center select-none ${className}`}>
            <img
              src="/logo-full-dark.png"
              alt={alt}
              className={`w-auto object-contain ${fullHeight}`}
              loading="eager"
            />
          </div>
        )
      }
      if (forceTheme === 'light') {
        return (
          <div className={`relative inline-flex items-center select-none ${className}`}>
            <img
              src="/logo-full-light.png"
              alt={alt}
              className={`w-auto object-contain ${fullHeight}`}
              loading="eager"
            />
          </div>
        )
      }
      return (
        <div className={`relative inline-flex items-center select-none ${className}`}>
          {/* Light Mode Logo */}
          <img
            src="/logo-full-light.png"
            alt={alt}
            className={`w-auto object-contain transition-opacity duration-200 dark:hidden ${fullHeight}`}
            loading="eager"
          />
          {/* Dark Mode Logo */}
          <img
            src="/logo-full-dark.png"
            alt={alt}
            className={`w-auto object-contain transition-opacity duration-200 hidden dark:block ${fullHeight}`}
            loading="eager"
          />
        </div>
      )
    }

    if (variant === 'mark') {
      if (forceTheme === 'dark') {
        return (
          <div className={`relative inline-flex items-center justify-center select-none ${markHeight} ${className}`}>
            <img
              src="/logo-mark-dark.png"
              alt={alt}
              className="h-full w-full object-contain"
              loading="eager"
            />
          </div>
        )
      }
      if (forceTheme === 'light') {
        return (
          <div className={`relative inline-flex items-center justify-center select-none ${markHeight} ${className}`}>
            <img
              src="/logo-mark.png"
              alt={alt}
              className="h-full w-full object-contain"
              loading="eager"
            />
          </div>
        )
      }
      return (
        <div className={`relative inline-flex items-center justify-center select-none ${markHeight} ${className}`}>
          {/* Light Mode Mark */}
          <img
            src="/logo-mark.png"
            alt={alt}
            className="h-full w-full object-contain dark:hidden"
            loading="eager"
          />
          {/* Dark Mode Mark */}
          <img
            src="/logo-mark-dark.png"
            alt={alt}
            className="h-full w-full object-contain hidden dark:block"
            loading="eager"
          />
        </div>
      )
    }

    // Default 'horizontal': Clean square mark icon + crisp responsive typography
    return (
      <div className={`inline-flex items-center gap-2.5 select-none ${className}`}>
        <div className={`relative shrink-0 flex items-center justify-center ${markHeight}`}>
          {forceTheme === 'dark' ? (
            <img
              src="/logo-mark-dark.png"
              alt=""
              aria-hidden="true"
              className="h-full w-full object-contain drop-shadow-xs"
              loading="eager"
            />
          ) : forceTheme === 'light' ? (
            <img
              src="/logo-mark.png"
              alt=""
              aria-hidden="true"
              className="h-full w-full object-contain drop-shadow-xs"
              loading="eager"
            />
          ) : (
            <>
              <img
                src="/logo-mark.png"
                alt=""
                aria-hidden="true"
                className="h-full w-full object-contain dark:hidden drop-shadow-xs"
                loading="eager"
              />
              <img
                src="/logo-mark-dark.png"
                alt=""
                aria-hidden="true"
                className="h-full w-full object-contain hidden dark:block drop-shadow-xs"
                loading="eager"
              />
            </>
          )}
        </div>
        <div className="flex flex-col">
          <span
            className={`font-bold tracking-tight ${
              forceTheme === 'dark'
                ? 'text-white'
                : forceTheme === 'light'
                ? 'text-slate-900'
                : 'text-foreground'
            } flex items-center gap-1 leading-tight ${
              size === 'xs'
                ? 'text-xs'
                : size === 'sm'
                ? 'text-sm'
                : size === 'md'
                ? 'text-base'
                : size === 'lg'
                ? 'text-xl'
                : 'text-2xl sm:text-3xl'
            }`}
          >
            MediTra <span className="text-[#059669] dark:text-[#10B981] font-black">AI</span>
          </span>
          {showTagline && (
            <span
              className={`uppercase tracking-widest ${
                forceTheme === 'dark' ? 'text-white/60' : forceTheme === 'light' ? 'text-slate-500' : 'text-muted-foreground'
              } font-semibold leading-none mt-0.5 ${
                size === 'xs' || size === 'sm' ? 'text-[8px]' : 'text-[9px] sm:text-[10px]'
              }`}
            >
              Clinical Intelligence Platform
            </span>
          )}
        </div>
      </div>
    )
  })()

  if (linkTo) {
    return (
      <Link
        to={linkTo}
        className="group inline-flex items-center transition-transform duration-200 hover:opacity-95 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 rounded-xl"
        aria-label={alt}
      >
        {content}
      </Link>
    )
  }

  return content
}
