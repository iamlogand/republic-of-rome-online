import { useState } from "react"

import {
  Placement,
  autoUpdate,
  flip,
  offset,
  safePolygon,
  shift,
  useDismiss,
  useFloating,
  useFocus,
  useHover,
  useInteractions,
  useRole,
} from "@floating-ui/react"

interface Options {
  placement: Placement
  role?: "tooltip"
  enabled?: boolean
  hoverable?: boolean
}

const useHoverFloating = ({
  placement,
  role,
  enabled = true,
  hoverable = true,
}: Options) => {
  const [isOpen, setIsOpen] = useState(false)

  if (isOpen && !enabled) setIsOpen(false)

  const { refs, floatingStyles, context } = useFloating({
    open: isOpen,
    onOpenChange: setIsOpen,
    placement,
    middleware: [offset(4), flip(), shift({ padding: 8 })],
    whileElementsMounted: autoUpdate,
  })

  const { getReferenceProps, getFloatingProps } = useInteractions([
    useHover(context, {
      enabled,
      delay: { open: 150, close: 0 },
      handleClose: hoverable ? safePolygon() : null,
    }),
    useFocus(context, { enabled }),
    useDismiss(context),
    useRole(context, { enabled: role !== undefined, role }),
  ])

  return {
    isOpen,
    refs,
    floatingStyles,
    context,
    getReferenceProps,
    getFloatingProps,
  }
}

export default useHoverFloating
