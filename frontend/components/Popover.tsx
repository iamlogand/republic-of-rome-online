"use client"

import { ReactNode } from "react"

import { FloatingFocusManager, FloatingPortal } from "@floating-ui/react"

import useHoverFloating from "@/hooks/useHoverFloating"

interface Props {
  trigger: ReactNode
  children: ReactNode
  className?: string
  triggerClassName?: string
}

const Popover = ({ trigger, children, className, triggerClassName }: Props) => {
  const {
    isOpen,
    refs,
    floatingStyles,
    context,
    getReferenceProps,
    getFloatingProps,
  } = useHoverFloating({ placement: "bottom-start" })

  return (
    <div className={className}>
      <button
        ref={refs.setReference}
        type="button"
        className={`cursor-default outline-none ${isOpen ? "bg-neutral-100" : ""} ${triggerClassName ?? ""}`}
        {...getReferenceProps()}
      >
        {trigger}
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
              // Above the combat calculator (z-index 1000), so popovers
              // triggered from inside it aren't hidden behind it
              className="z-[1100]"
              {...getFloatingProps()}
            >
              <div className="w-max rounded border border-neutral-300 bg-white p-4 shadow-lg">
                {children}
              </div>
            </div>
          </FloatingFocusManager>
        </FloatingPortal>
      )}
    </div>
  )
}

export default Popover
