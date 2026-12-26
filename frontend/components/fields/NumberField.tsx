import { useState } from "react"

interface BaseProps {
  value: number
  onChange: (value: number) => void
  min?: number
  max?: number
  id?: string
  required?: boolean
  disabled?: boolean
}

interface InlineProps extends BaseProps {
  variant: "inline"
}

interface FormProps extends BaseProps {
  variant: "form"
  label: string
  className?: string
  hideSlider?: boolean
}

type NumberFieldProps = InlineProps | FormProps

interface FieldProps extends BaseProps {
  hideSlider?: boolean
}

const useNumberInput = (value: number, onChange: (value: number) => void, min?: number, max?: number) => {
  const [display, setDisplay] = useState(String(value))
  const [prevValue, setPrevValue] = useState(value)

  if (prevValue !== value) {
    setPrevValue(value)
    if (display !== "" || value !== 0) {
      setDisplay(String(value))
    }
  }

  const handleChange = (raw: string) => {
    setDisplay(raw)
    if (raw === "-") return
    if (raw === "") {
      onChange(0)
      return
    }
    const parsed = Number(raw)
    if (Number.isNaN(parsed)) return
    const clamped =
      min !== undefined && max !== undefined
        ? Math.min(Math.max(parsed, min), max)
        : min !== undefined
          ? Math.max(parsed, min)
          : max !== undefined
            ? Math.min(parsed, max)
            : parsed
    onChange(clamped)
  }

  return { display, handleChange }
}

const Field = ({
  value,
  onChange,
  min,
  max,
  id,
  required,
  disabled,
  hideSlider,
}: FieldProps) => {
  const showSlider =
    !hideSlider && min !== undefined && max !== undefined && min < max
  const { display, handleChange } = useNumberInput(value, onChange, min, max)

  return (
    <div className="flex items-center gap-4">
      <div className="flex items-center gap-2">
        <input
          id={id}
          type="number"
          min={min}
          max={max}
          value={display}
          onChange={(e) => handleChange(e.target.value)}
          required={required}
          disabled={disabled}
          className="w-[60px] rounded-md border border-blue-600 pl-1 disabled:cursor-not-allowed disabled:bg-neutral-100"
        />
      </div>
      {showSlider && (
        <div className="flex w-full items-center justify-center">
          <button
            type="button"
            className={`w-10 cursor-default px-2 text-sm ${value !== min && "text-neutral-400"}`}
            onClick={() => onChange(min)}
            disabled={disabled}
          >
            {min}
          </button>
          <input
            type="range"
            min={min}
            max={max}
            value={value}
            onChange={(e) => onChange(Number(e.target.value))}
            disabled={disabled}
            className="w-full disabled:cursor-not-allowed"
          />
          <button
            type="button"
            className={`w-10 cursor-default px-2 text-sm ${value !== max && "text-neutral-400"}`}
            onClick={() => onChange(max)}
            disabled={disabled}
          >
            {max}
          </button>
        </div>
      )}
    </div>
  )
}

const NumberField = ({
  variant,
  value,
  onChange,
  min,
  max,
  id,
  required,
  disabled,
  ...rest
}: NumberFieldProps) => {
  const { display, handleChange } = useNumberInput(value, onChange, min, max)

  if (variant === "inline") {
    return (
      <input
        id={id}
        type="number"
        min={min}
        max={max}
        value={display}
        onChange={(e) => handleChange(e.target.value)}
        required={required}
        disabled={disabled}
        className="w-[60px] rounded-md border border-blue-600 pl-1 disabled:cursor-not-allowed disabled:bg-neutral-100"
      />
    )
  }

  const { label, className, hideSlider } = rest as FormProps

  return (
    <div
      className={`flex w-[350px] flex-col gap-1${className ? ` ${className}` : ""}`}
    >
      {label && (
        <label htmlFor={id} className="font-semibold">
          {label}
        </label>
      )}
      <Field
        value={value}
        onChange={onChange}
        min={min}
        max={max}
        id={id}
        required={required}
        disabled={disabled}
        hideSlider={hideSlider}
      />
    </div>
  )
}

export default NumberField
