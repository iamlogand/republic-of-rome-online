"use client"

import { ReactNode, useState } from "react"

import {
  FloatingFocusManager,
  FloatingPortal,
  autoUpdate,
  flip,
  offset,
  safePolygon,
  shift,
  useClick,
  useDismiss,
  useFloating,
  useFocus,
  useHover,
  useInteractions,
} from "@floating-ui/react"

interface BaseProps {
  disabled?: boolean
  dimWhenDisabled?: boolean
}

interface HoverProps extends BaseProps {
  mode?: "hover"
  trigger: ReactNode
  children: ReactNode
}

interface ClickProps extends BaseProps {
  mode: "click"
  trigger: ReactNode | ((props: { open: boolean }) => ReactNode)
  children: ReactNode | ((props: { close: () => void }) => ReactNode)
}

type PopoverProps = HoverProps | ClickProps

const Popover = (props: PopoverProps) => {
  const { disabled, dimWhenDisabled = true, mode = "hover" } = props
  const [isOpen, setIsOpen] = useState(false)

  const { refs, floatingStyles, context } = useFloating({
    open: isOpen,
    onOpenChange: setIsOpen,
    placement: "bottom-start",
    middleware: [offset(4), flip(), shift({ padding: 8 })],
    whileElementsMounted: autoUpdate,
  })

  const hover = useHover(context, {
    delay: { open: 150, close: 0 },
    handleClose: safePolygon(),
    enabled: mode === "hover",
  })
  const click = useClick(context, {
    enabled: mode === "click",
  })
  const focus = useFocus(context, {
    enabled: mode === "hover",
  })
  const dismiss = useDismiss(context)
  const { getReferenceProps, getFloatingProps } = useInteractions([
    hover,
    click,
    focus,
    dismiss,
  ])

  const triggerContent: ReactNode =
    mode === "click" && typeof props.trigger === "function"
      ? props.trigger({ open: isOpen })
      : (props.trigger as ReactNode)

  const floatingContent: ReactNode =
    mode === "click" && typeof props.children === "function"
      ? props.children({ close: () => setIsOpen(false) })
      : (props.children as ReactNode)

  return (
    <>
      <button
        ref={refs.setReference}
        type="button"
        disabled={disabled}
        aria-haspopup={mode === "click" ? "listbox" : undefined}
        aria-expanded={mode === "click" ? isOpen : undefined}
        className={`${mode === "click" ? "cursor-pointer" : "cursor-default"} ${isOpen ? "bg-neutral-100" : ""} disabled:cursor-not-allowed ${dimWhenDisabled ? "disabled:opacity-50" : ""}`}
        {...getReferenceProps()}
      >
        {triggerContent}
      </button>
      {isOpen && (
        <FloatingPortal>
          <FloatingFocusManager
            context={context}
            modal={false}
            initialFocus={-1}
          >
            <div
              ref={refs.setFloating}
              style={floatingStyles}
              // Above all dialogs (which start at z-index 1000 and
              // increment with each bringToFront call)
              className="z-[9999]"
              {...getFloatingProps()}
            >
              {floatingContent}
            </div>
          </FloatingFocusManager>
        </FloatingPortal>
      )}
    </>
  )
}

export default Popover
