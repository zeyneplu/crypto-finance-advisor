import { useEffect, useState } from 'react'

// Width of an element, so SVG charts draw at real size (text stays legible)
// instead of being scaled. Falls back where layout cannot be measured (tests).
export default function useWidth(ref, fallback = 640, min = 300) {
  const [width, setWidth] = useState(fallback)
  useEffect(() => {
    const el = ref.current
    if (!el || typeof ResizeObserver === 'undefined') return undefined
    const observer = new ResizeObserver(([entry]) => {
      const w = Math.round(entry.contentRect.width)
      if (w > 0) setWidth(Math.max(min, w))
    })
    observer.observe(el)
    return () => observer.disconnect()
  }, [ref, min])
  return width
}
