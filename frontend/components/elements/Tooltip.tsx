"use client"

import { useCallback, useLayoutEffect, useRef, useState } from "react"
import { createPortal } from "react-dom"

interface TooltipProps {
  content?: React.ReactNode | React.ReactNode[]
  children: React.ReactNode
  delay?: number
}

const Tooltip = ({
  content,
  children,
  delay = 500,
}: TooltipProps) => {
  const [visible, setVisible] = useState(false)
  const [style, setStyle] = useState<React.CSSProperties>({})
  const anchorRef = useRef<HTMLSpanElement>(null)
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  const handleMouseEnter = useCallback(() => {
    timerRef.current = setTimeout(() => setVisible(true), delay)
  }, [delay])

  const handleMouseLeave = useCallback(() => {
    if (timerRef.current) clearTimeout(timerRef.current)
    timerRef.current = null
    setVisible(false)
  }, [])

  const handleFocus = useCallback(() => setVisible(true), [])
  const handleBlur = useCallback(() => setVisible(false), [])

  useLayoutEffect(() => {
    if (!visible) return
    const anchor = anchorRef.current
    if (!anchor) return
    const rect = anchor.getBoundingClientRect()
    setStyle({
      position: "fixed",
      left: rect.left + rect.width / 2,
      top: rect.top,
      transform: "translate(-50%, -100%)",
      marginTop: -4,
    })
  }, [visible])

  return (
    <span
      ref={anchorRef}
      onMouseEnter={handleMouseEnter}
      onMouseLeave={handleMouseLeave}
      onFocus={handleFocus}
      onBlur={handleBlur}
      tabIndex={0}
      role="note"
      className="inline-flex"
    >
      {children}
      {visible &&
        content &&
        createPortal(
          <div
            className="pointer-events-none flex flex-col items-center"
            style={{ ...style, zIndex: 10000 }}
          >
            <div className="w-max max-w-xs rounded bg-neutral-800 px-3 py-2 text-sm text-white shadow-lg">
              {Array.isArray(content) && content.length > 1 ? (
                <ul className="list-disc pl-4">
                  {content.map((item, i) => (
                    <li key={i}>{item}</li>
                  ))}
                </ul>
              ) : (
                content
              )}
            </div>
            <div className="h-0 w-0 border-x-[6px] border-t-[6px] border-x-transparent border-t-neutral-800" />
          </div>,
          document.body,
        )}
    </span>
  )
}

export default Tooltip
