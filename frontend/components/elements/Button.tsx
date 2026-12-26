import Tooltip from "@/components/elements/Tooltip"

interface ButtonProps {
  onClick: () => void
  disabled?: boolean
  disabledReason?: string | string[]
  className?: string
  children: React.ReactNode
}

const Button = ({
  onClick,
  disabled,
  disabledReason,
  className,
  children,
}: ButtonProps) => {
  return (
    <Tooltip content={disabled && disabledReason ? disabledReason : undefined}>
      <button
        type="button"
        onClick={onClick}
        disabled={disabled}
        className={className}
      >
        {children}
      </button>
    </Tooltip>
  )
}

export default Button
