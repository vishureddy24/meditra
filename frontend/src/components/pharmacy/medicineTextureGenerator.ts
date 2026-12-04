import * as THREE from 'three'
import type { MedicationCatalogItem } from '@/types/pharmacy'

function createHiDPICanvas(width: number, height: number) {
  const canvas = document.createElement('canvas')
  canvas.width = width
  canvas.height = height
  const ctx = canvas.getContext('2d')
  if (ctx) {
    ctx.imageSmoothingEnabled = true
    ctx.imageSmoothingQuality = 'high'
  }
  return { canvas, ctx }
}

function drawBarcode(ctx: CanvasRenderingContext2D, x: number, y: number, width: number, height: number, code: string) {
  ctx.save()
  ctx.fillStyle = '#0F172A'
  const barCount = 42
  const barWidth = width / barCount
  let hash = 0
  for (let i = 0; i < code.length; i++) {
    hash = (hash << 5) - hash + code.charCodeAt(i)
    hash |= 0
  }

  for (let i = 0; i < barCount; i++) {
    const isDark = (Math.abs(hash * (i + 13)) % 7) > 2
    if (isDark) {
      ctx.fillRect(x + i * barWidth, y, barWidth * 0.75, height)
    }
  }
  ctx.font = '10px monospace'
  ctx.fillStyle = '#475569'
  ctx.textAlign = 'center'
  ctx.fillText(code, x + width / 2, y + height + 14)
  ctx.restore()
}

export function generateBoxFrontTexture(item: MedicationCatalogItem): THREE.CanvasTexture {
  const { canvas, ctx } = createHiDPICanvas(1024, 1024)
  if (!ctx) return new THREE.CanvasTexture(canvas)

  // Background base
  ctx.fillStyle = '#FFFFFF'
  ctx.fillRect(0, 0, 1024, 1024)

  // Top color banner with package_theme_color
  const primaryColor = item.package_theme_color || '#2563EB'
  const accentColor = item.accent_color || '#0284C7'

  const grad = ctx.createLinearGradient(0, 0, 1024, 280)
  grad.addColorStop(0, primaryColor)
  grad.addColorStop(1, accentColor)
  ctx.fillStyle = grad
  ctx.fillRect(0, 0, 1024, 260)

  // Geometric clean medical pattern on banner
  ctx.strokeStyle = 'rgba(255, 255, 255, 0.15)'
  ctx.lineWidth = 3
  for (let i = -100; i < 1100; i += 70) {
    ctx.beginPath()
    ctx.moveTo(i, 0)
    ctx.lineTo(i + 150, 260)
    ctx.stroke()
  }

  // Top header text
  ctx.fillStyle = 'rgba(255, 255, 255, 0.95)'
  ctx.font = 'bold 28px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
  ctx.fillText('MediTra Clinical Dispensing', 50, 70)

  // Rx or OTC Pill badge
  const isRx = item.requires_prescription
  ctx.fillStyle = isRx ? '#EF4444' : '#10B981'
  ctx.beginPath()
  ctx.roundRect(830, 42, 140, 48, 24)
  ctx.fill()
  ctx.fillStyle = '#FFFFFF'
  ctx.font = 'bold 24px monospace'
  ctx.textAlign = 'center'
  ctx.fillText(isRx ? 'Rx ONLY' : 'OTC', 900, 75)

  // Main Brand Name
  ctx.textAlign = 'left'
  ctx.fillStyle = '#0F172A'
  ctx.font = 'bold 76px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
  ctx.fillText(item.brand_name, 50, 390)

  // Strength pill badge next to or under brand
  ctx.fillStyle = primaryColor + '18'
  ctx.beginPath()
  ctx.roundRect(50, 420, 260, 56, 12)
  ctx.fill()
  ctx.fillStyle = primaryColor
  ctx.font = 'bold 36px monospace'
  ctx.fillText(item.strength, 70, 462)

  // Generic name
  ctx.fillStyle = '#475569'
  ctx.font = '500 36px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
  ctx.fillText(item.generic_name, 50, 530)

  // Category line
  ctx.fillStyle = '#64748B'
  ctx.font = '30px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
  ctx.fillText(`Category: ${item.category}`, 50, 580)

  // Active Ingredients Box
  ctx.fillStyle = '#F8FAFC'
  ctx.strokeStyle = '#E2E8F0'
  ctx.lineWidth = 2
  ctx.beginPath()
  ctx.roundRect(50, 630, 924, 180, 16)
  ctx.fill()
  ctx.stroke()

  ctx.fillStyle = '#334155'
  ctx.font = 'bold 26px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
  ctx.fillText('COMPOSITION & ACTIVE FORMULATION:', 75, 680)

  ctx.fillStyle = '#475569'
  ctx.font = '24px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
  const ingredientsText = item.active_ingredients.join(', ') || item.generic_name
  ctx.fillText(ingredientsText.length > 55 ? ingredientsText.slice(0, 52) + '...' : ingredientsText, 75, 725)
  ctx.fillText(`RxNorm Concept UID: ${item.rxnorm_code || 'Standardized'}`, 75, 770)

  // Bottom Footer with Barcode and Medical Cross
  drawBarcode(ctx, 50, 870, 360, 70, `MED-${item.medication_id.toUpperCase().replace(/[^A-Z0-9]/g, '').slice(0, 10)}`)

  // Tamper evident seal badge
  ctx.fillStyle = '#F1F5F9'
  ctx.beginPath()
  ctx.roundRect(740, 860, 230, 90, 14)
  ctx.fill()
  ctx.strokeStyle = primaryColor
  ctx.lineWidth = 2
  ctx.stroke()

  ctx.fillStyle = primaryColor
  ctx.font = 'bold 20px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
  ctx.textAlign = 'center'
  ctx.fillText('CLINICALLY VERIFIED', 855, 900)
  ctx.font = '16px monospace'
  ctx.fillStyle = '#64748B'
  ctx.fillText('SECURITY SEAL', 855, 930)

  const texture = new THREE.CanvasTexture(canvas)
  texture.needsUpdate = true
  return texture
}

export function generateBoxBackTexture(item: MedicationCatalogItem): THREE.CanvasTexture {
  const { canvas, ctx } = createHiDPICanvas(1024, 1024)
  if (!ctx) return new THREE.CanvasTexture(canvas)

  ctx.fillStyle = '#F8FAFC'
  ctx.fillRect(0, 0, 1024, 1024)

  const primaryColor = item.package_theme_color || '#2563EB'

  // Header band
  ctx.fillStyle = '#0F172A'
  ctx.fillRect(0, 0, 1024, 90)
  ctx.fillStyle = '#FFFFFF'
  ctx.font = 'bold 30px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
  ctx.textAlign = 'left'
  ctx.fillText('PRODUCT SPECIFICATIONS & DOSAGE', 50, 58)

  // Warning Banner
  const isRx = item.requires_prescription
  ctx.fillStyle = isRx ? '#FEF2F2' : '#F0FDF4'
  ctx.strokeStyle = isRx ? '#F87171' : '#4ADE80'
  ctx.lineWidth = 2
  ctx.beginPath()
  ctx.roundRect(50, 120, 924, 110, 12)
  ctx.fill()
  ctx.stroke()

  ctx.fillStyle = isRx ? '#991B1B' : '#166534'
  ctx.font = 'bold 22px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
  ctx.fillText(
    isRx
      ? 'SCHEDULE H PRESCRIPTION DRUG — CAUTION:'
      : 'OVER THE COUNTER (OTC) MEDICATION — GENERAL SALE:',
    70,
    160,
  )
  ctx.font = '19px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
  ctx.fillText(
    isRx
      ? 'To be sold by retail on the prescription of a Registered Medical Practitioner only.'
      : 'Take according to standard medical package insert guidelines or clinical instructions.',
    70,
    200,
  )

  // Administration and Instructions
  ctx.fillStyle = '#0F172A'
  ctx.font = 'bold 24px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
  ctx.fillText('DOSAGE & CLINICAL ADMINISTRATION:', 50, 270)
  ctx.font = '22px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
  ctx.fillStyle = '#334155'
  ctx.fillText(item.dosage_instructions || 'As directed by the physician.', 50, 310)

  // Storage
  ctx.fillStyle = '#0F172A'
  ctx.font = 'bold 24px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
  ctx.fillText('STORAGE CONDITIONS:', 50, 380)
  ctx.font = '22px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
  ctx.fillStyle = '#334155'
  ctx.fillText(item.storage_instructions || 'Store below 25°C. Protect from moisture and direct sunlight.', 50, 420)

  // Clinical Precautions List
  ctx.fillStyle = '#0F172A'
  ctx.font = 'bold 24px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
  ctx.fillText('CLINICAL PRECAUTIONS & CONTRAINDICATIONS:', 50, 490)
  ctx.font = '20px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
  ctx.fillStyle = '#475569'

  const precautions = item.clinical_precautions.length > 0
    ? item.clinical_precautions.slice(0, 3)
    : ['Keep out of reach of children.', 'Do not use if tamper-evident seal is broken.', 'Consult physician if symptoms persist.']

  precautions.forEach((p, idx) => {
    ctx.fillText(`• ${p}`, 50, 535 + idx * 40)
  })

  // Manufacturer and Batch details box
  ctx.fillStyle = '#FFFFFF'
  ctx.strokeStyle = '#CBD5E1'
  ctx.beginPath()
  ctx.roundRect(50, 680, 924, 180, 12)
  ctx.fill()
  ctx.stroke()

  ctx.fillStyle = '#64748B'
  ctx.font = 'bold 20px monospace'
  ctx.fillText(`BATCH NO: MED-2026-${item.medication_id.toUpperCase().replace(/[^A-Z0-9]/g, '').slice(0, 6)}`, 80, 725)
  ctx.fillText('MFD DATE: OCT 2026', 80, 765)
  ctx.fillText('EXP DATE: SEP 2028', 80, 805)
  ctx.fillText(`M.R.P. (INCL. TAXES): ₹${item.price_inr.toFixed(2)}`, 80, 845)

  // QR and barcode
  drawBarcode(ctx, 580, 705, 360, 80, `49021${item.rxnorm_code || '88392'}`)

  // MediTra watermark
  ctx.fillStyle = primaryColor + '60'
  ctx.font = 'bold 26px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
  ctx.textAlign = 'center'
  ctx.fillText('MediTra Clinical Pharmacovigilance Network', 512, 940)

  const texture = new THREE.CanvasTexture(canvas)
  texture.needsUpdate = true
  return texture
}

export function generateBottleLabelTexture(item: MedicationCatalogItem): THREE.CanvasTexture {
  const { canvas, ctx } = createHiDPICanvas(2048, 1024)
  if (!ctx) return new THREE.CanvasTexture(canvas)

  ctx.fillStyle = '#FFFFFF'
  ctx.fillRect(0, 0, 2048, 1024)

  const primaryColor = item.package_theme_color || '#2563EB'
  const accentColor = item.accent_color || '#0284C7'

  // Accent top and bottom stripes
  ctx.fillStyle = primaryColor
  ctx.fillRect(0, 0, 2048, 40)
  ctx.fillRect(0, 984, 2048, 40)

  // Left Column (Directions & Storage)
  ctx.fillStyle = '#0F172A'
  ctx.font = 'bold 36px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
  ctx.fillText('DIRECTIONS FOR USE', 80, 140)
  ctx.font = '30px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
  ctx.fillStyle = '#334155'
  ctx.fillText(item.dosage_instructions || 'Take 1 unit daily as advised.', 80, 210)

  ctx.fillStyle = '#0F172A'
  ctx.font = 'bold 36px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
  ctx.fillText('STORAGE & SAFETY', 80, 320)
  ctx.font = '28px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
  ctx.fillStyle = '#334155'
  ctx.fillText(item.storage_instructions || 'Store at 20°C - 25°C tightly closed.', 80, 380)

  ctx.fillStyle = '#DC2626'
  ctx.font = 'bold 28px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
  ctx.fillText('WARNING: KEEP OUT OF REACH OF CHILDREN', 80, 480)

  drawBarcode(ctx, 80, 620, 480, 120, `BTL-${item.medication_id.toUpperCase().slice(0, 8)}`)

  // Center Column (Main Brand and Identity)
  ctx.fillStyle = primaryColor + '12'
  ctx.fillRect(720, 40, 620, 944)

  ctx.fillStyle = item.requires_prescription ? '#DC2626' : '#16A34A'
  ctx.beginPath()
  ctx.roundRect(880, 100, 300, 60, 30)
  ctx.fill()
  ctx.fillStyle = '#FFFFFF'
  ctx.font = 'bold 32px monospace'
  ctx.textAlign = 'center'
  ctx.fillText(item.requires_prescription ? 'PRESCRIPTION Rx' : 'OTC MEDICATION', 1030, 142)

  ctx.textAlign = 'center'
  ctx.fillStyle = '#0F172A'
  ctx.font = 'bold 84px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
  ctx.fillText(item.brand_name, 1030, 320)

  ctx.fillStyle = primaryColor
  ctx.font = 'bold 52px monospace'
  ctx.fillText(item.strength, 1030, 400)

  ctx.fillStyle = '#475569'
  ctx.font = '500 40px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
  ctx.fillText(item.generic_name, 1030, 470)

  ctx.fillStyle = '#64748B'
  ctx.font = '32px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
  ctx.fillText(`Category: ${item.category}`, 1030, 530)
  ctx.fillText('60 High-Potency Capsules', 1030, 580)

  // MediTra Seal
  ctx.strokeStyle = primaryColor
  ctx.lineWidth = 4
  ctx.beginPath()
  ctx.arc(1030, 780, 80, 0, Math.PI * 2)
  ctx.stroke()
  ctx.fillStyle = primaryColor
  ctx.font = 'bold 24px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
  ctx.fillText('MEDITRA AI', 1030, 770)
  ctx.font = '18px monospace'
  ctx.fillText('VERIFIED LABS', 1030, 805)

  // Right Column (Facts Panel)
  ctx.textAlign = 'left'
  ctx.strokeStyle = '#CBD5E1'
  ctx.lineWidth = 2
  ctx.strokeRect(1420, 100, 550, 750)

  ctx.fillStyle = '#0F172A'
  ctx.fillRect(1420, 100, 550, 70)
  ctx.fillStyle = '#FFFFFF'
  ctx.font = 'bold 36px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
  ctx.fillText('Drug Facts / Ingredients', 1440, 150)

  ctx.fillStyle = '#0F172A'
  ctx.font = 'bold 28px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
  ctx.fillText('Active Ingredients:', 1440, 220)
  ctx.font = '26px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
  ctx.fillStyle = '#334155'
  ctx.fillText(`${item.generic_name} (${item.strength})`, 1440, 260)

  ctx.fillStyle = '#0F172A'
  ctx.font = 'bold 28px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
  ctx.fillText('RxNorm Concept:', 1440, 340)
  ctx.font = '26px monospace'
  ctx.fillStyle = '#334155'
  ctx.fillText(item.rxnorm_code || 'Standardized RxNorm', 1440, 380)

  ctx.fillStyle = '#0F172A'
  ctx.font = 'bold 28px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
  ctx.fillText('Batch & Quality Control:', 1440, 460)
  ctx.font = '24px monospace'
  ctx.fillStyle = '#475569'
  ctx.fillText(`LOT: BTL-2026-${item.medication_id.toUpperCase().slice(0, 6)}`, 1440, 510)
  ctx.fillText('EXP: 11/2028', 1440, 550)
  ctx.fillText(`MRP: ₹${item.price_inr.toFixed(2)}`, 1440, 590)

  const texture = new THREE.CanvasTexture(canvas)
  texture.needsUpdate = true
  return texture
}

export function generateBlisterFoilTexture(item: MedicationCatalogItem): THREE.CanvasTexture {
  const { canvas, ctx } = createHiDPICanvas(1024, 1024)
  if (!ctx) return new THREE.CanvasTexture(canvas)

  // Metallic aluminum background
  const metalGrad = ctx.createLinearGradient(0, 0, 1024, 1024)
  metalGrad.addColorStop(0, '#E2E8F0')
  metalGrad.addColorStop(0.3, '#F8FAFC')
  metalGrad.addColorStop(0.5, '#CBD5E1')
  metalGrad.addColorStop(0.8, '#F1F5F9')
  metalGrad.addColorStop(1, '#94A3B8')
  ctx.fillStyle = metalGrad
  ctx.fillRect(0, 0, 1024, 1024)

  // Cross-hatch metallic foil texture
  ctx.strokeStyle = 'rgba(255, 255, 255, 0.4)'
  ctx.lineWidth = 1
  for (let i = 0; i < 1024; i += 12) {
    ctx.beginPath()
    ctx.moveTo(i, 0)
    ctx.lineTo(i, 1024)
    ctx.stroke()
    ctx.beginPath()
    ctx.moveTo(0, i)
    ctx.lineTo(1024, i)
    ctx.stroke()
  }

  // 10 blister cavity markings (2 rows x 5 columns)
  ctx.strokeStyle = 'rgba(71, 85, 105, 0.3)'
  ctx.lineWidth = 2
  for (let col = 0; col < 5; col++) {
    for (let row = 0; row < 2; row++) {
      const cx = 110 + col * 195
      const cy = 250 + row * 450
      ctx.beginPath()
      ctx.ellipse(cx, cy, 75, 130, 0, 0, Math.PI * 2)
      ctx.stroke()
    }
  }

  // Repeated angled print
  ctx.save()
  ctx.translate(512, 512)
  ctx.rotate(-Math.PI / 4)
  ctx.textAlign = 'center'
  ctx.font = 'bold 26px monospace'
  ctx.fillStyle = item.package_theme_color || '#1E40AF'

  for (let y = -900; y < 900; y += 120) {
    ctx.fillText(`${item.brand_name.toUpperCase()} • ${item.strength} • B.NO. ${item.medication_id.toUpperCase().slice(0, 6)} • EXP 08/28`, 0, y)
  }
  ctx.restore()

  const texture = new THREE.CanvasTexture(canvas)
  texture.needsUpdate = true
  return texture
}
