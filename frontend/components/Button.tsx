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
  disabledReason?: string | string[]
  className?: string
  children: React.ReactNode
}) => {
  const button = (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      className={className}
    >
      {children}
    </button>
  )

  if (disabled && disabledReason) {
    return <Tooltip content={disabledReason}>{button}</Tooltip>
  }

  return button
}

export default Button
