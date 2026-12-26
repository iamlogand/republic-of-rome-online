"use client"

import { HTMLProps, ReactElement, cloneElement } from "react"

import { FloatingPortal, useMergeRefs } from "@floating-ui/react"

import useHoverFloating from "@/hooks/useHoverFloating"

interface Props {
  content: string | null
  hoverable?: boolean
  children: ReactElement<HTMLProps<HTMLElement>>
}

const Tooltip = ({ content, hoverable, children }: Props) => {
  const { isOpen, refs, floatingStyles, getReferenceProps, getFloatingProps } =
    useHoverFloating({
      placement: "top",
      role: "tooltip",
      enabled: !!content,
      hoverable,
    })
  const ref = useMergeRefs([refs.setReference, children.props.ref])

  return (
    <>
      {cloneElement(children, getReferenceProps({ ...children.props, ref }))}
      {isOpen && (
        <FloatingPortal>
          <div
            ref={refs.setFloating}
            style={floatingStyles}
            className="z-[1100] w-max max-w-xs rounded bg-neutral-800 px-3 py-2 text-sm text-white shadow-lg"
            {...getFloatingProps()}
          >
            {content}
          </div>
        </FloatingPortal>
      )}
    </>
  )
}

export default Tooltip
