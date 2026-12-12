"use client"

import {
  forwardRef,
  useCallback,
  useEffect,
  useImperativeHandle,
  useRef,
  useState,
} from "react"

interface Props {
  title: string
  width: number
  zIndex?: number
  onFocus?: () => void
  children: React.ReactNode
}

export interface DraggableDialogHandle {
  open: () => void
  close: () => void
}

const DraggableDialog = forwardRef<DraggableDialogHandle, Props>(
  function DraggableDialog(
    { title, width, zIndex = 1000, onFocus, children },
    ref,
  ) {
    const [isOpen, setIsOpen] = useState(false)
    const [position, setPosition] = useState({ x: 0, y: 10 })
    const [dragging, setDragging] = useState(false)
    const offsetRef = useRef({ x: 0, y: 0 })

    useEffect(() => {
      setPosition({ x: (window.innerWidth - width) / 2, y: 10 })
    }, [width])

    const handleOpen = () => {
      if (isOpen) {
        setPosition({
          x: (window.innerWidth - width) / 2,
          y: 20,
        })
      }
      setIsOpen(true)
    }

    const handleClose = () => setIsOpen(false)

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
        className="rounded-lg border border-neutral-400 bg-white shadow-lg"
        style={{
          position: "fixed",
          top: position.y,
          left: position.x,
          zIndex,
          cursor: dragging ? "grabbing" : "default",
          width: `${width}px`,
          display: isOpen ? "block" : "none",
        }}
        onMouseDown={onFocus}
      >
        <div
          className="flex cursor-grab select-none items-center justify-between px-6 py-4"
          onMouseDown={handleMouseDown}
        >
          <h2 className="text-xl">{title}</h2>
          <button
            onClick={handleClose}
            className="text-neutral-600 hover:text-black"
          >
            ✕
          </button>
        </div>
        {children}
      </div>
    )
  },
)

export default DraggableDialog
