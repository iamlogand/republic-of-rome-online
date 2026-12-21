"use client"

import {
  forwardRef,
  useCallback,
  useEffect,
  useImperativeHandle,
  useLayoutEffect,
  useRef,
  useState,
} from "react"

interface DialogProps {
  title: string
  width: number
  onClose?: () => void
  scrollable?: boolean
  children: React.ReactNode
}

export interface DraggableDialogHandle {
  open: () => void
  close: () => void
}

let globalZIndex = 1000

const Dialog = forwardRef<DraggableDialogHandle, DialogProps>(
  function DraggableDialog(
    { title, width, onClose, scrollable = true, children },
    ref,
  ) {
    const [phase, setPhase] = useState<"closed" | "measuring" | "open">(
      "closed",
    )
    const [position, setPosition] = useState({ x: 0, y: 0 })
    const [ownZIndex, setOwnZIndex] = useState(1000)
    const [dragging, setDragging] = useState(false)
    const offsetRef = useRef({ x: 0, y: 0 })
    const divRef = useRef<HTMLDivElement>(null)

    const centeredPosition = useCallback(() => {
      const h = divRef.current?.offsetHeight ?? 0
      return {
        x: (window.innerWidth - width) / 2,
        y: (window.innerHeight - h) / 2,
      }
    }, [width])

    useLayoutEffect(() => {
      if (phase === "measuring") {
        setPosition(centeredPosition())
        setPhase("open")
      }
    }, [phase, centeredPosition])

    const bringToFront = () => {
      setOwnZIndex(++globalZIndex)
    }

    const handleOpen = () => {
      if (phase === "open") {
        setPosition(centeredPosition())
      } else {
        setPhase("measuring")
      }
      bringToFront()
    }

    const handleClose = () => {
      setPhase("closed")
      onClose?.()
    }

    useImperativeHandle(ref, () => ({ open: handleOpen, close: handleClose }))

    const handleMouseDown = (e: React.MouseEvent) => {
      setDragging(true)
      offsetRef.current = {
        x: e.clientX - position.x,
        y: e.clientY - position.y,
      }
    }

    const handleMouseMove = useCallback(
      (e: MouseEvent) => {
        if (dragging) {
          setPosition({
            x: e.clientX - offsetRef.current.x,
            y: e.clientY - offsetRef.current.y,
          })
        }
      },
      [dragging],
    )

    const handleMouseUp = useCallback(() => setDragging(false), [])

    useEffect(() => {
      if (dragging) {
        document.addEventListener("mousemove", handleMouseMove)
        document.addEventListener("mouseup", handleMouseUp)
      } else {
        document.removeEventListener("mousemove", handleMouseMove)
        document.removeEventListener("mouseup", handleMouseUp)
      }
      return () => {
        document.removeEventListener("mousemove", handleMouseMove)
        document.removeEventListener("mouseup", handleMouseUp)
      }
    }, [dragging, handleMouseMove, handleMouseUp])

    return (
      <div
        ref={divRef}
        role="dialog"
        aria-labelledby={`dialog-title-${ownZIndex}`}
        className="flex flex-col rounded-lg border border-neutral-400 bg-white shadow-lg"
        style={{
          position: "fixed",
          top: position.y,
          left: position.x,
          zIndex: ownZIndex,
          cursor: dragging ? "grabbing" : "default",
          width: `${width}px`,
          maxHeight: "85vh",
          visibility: phase === "measuring" ? "hidden" : "visible",
          display: phase === "closed" ? "none" : "flex",
        }}
        onMouseDown={bringToFront}
      >
        <div
          className="flex shrink-0 cursor-grab select-none items-center justify-between px-6 py-4"
          onMouseDown={handleMouseDown}
        >
          <h2 id={`dialog-title-${ownZIndex}`} className="text-xl">{title}</h2>
          <button
            onClick={handleClose}
            className="text-neutral-600 hover:text-black"
          >
            ✕
          </button>
        </div>
        <div
          className={
            scrollable ? "overflow-y-auto" : "flex min-h-0 flex-1 flex-col"
          }
        >
          {children}
        </div>
      </div>
    )
  },
)

export default Dialog
