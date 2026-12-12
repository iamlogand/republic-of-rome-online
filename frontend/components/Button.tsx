import { useCallback, useRef, useState } from "react"

import Tooltip from "@/components/Tooltip"

const Button = ({
  onClick,
  disabled,
  disabledReason,
  className,
  children,
}: {
  onClick: () => void
  disabled?: boolean
  disabledReason?: string
  className?: string
  children: React.ReactNode
}) => {
  const [showTooltip, setShowTooltip] = useState(false)
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  const handleMouseEnter = useCallback(() => {
    if (!disabled || !disabledReason) return
    timerRef.current = setTimeout(() => setShowTooltip(true), 500)
  }, [disabled, disabledReason])

  const handleMouseLeave = useCallback(() => {
    if (timerRef.current) clearTimeout(timerRef.current)
    timerRef.current = null
    setShowTooltip(false)
  }, [])

  return (
    <div
      className="relative"
      onMouseEnter={handleMouseEnter}
      onMouseLeave={handleMouseLeave}
    >
      <button
        type="button"
        onClick={onClick}
        disabled={disabled}
        className={className}
      >
        {children}
      </button>
      {showTooltip && disabledReason && <Tooltip text={disabledReason} />}
    </div>
  )
}

export default Button
