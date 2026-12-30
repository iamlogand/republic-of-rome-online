import { useImperativeHandle, useRef } from "react"

import type { DraggableDialogHandle } from "@/components/elements/Dialog"

const useDraggableDialog = (ref: React.ForwardedRef<DraggableDialogHandle>) => {
  const dialogRef = useRef<DraggableDialogHandle>(null)
  useImperativeHandle(ref, () => ({
    open: () => dialogRef.current?.open(),
    close: () => dialogRef.current?.close(),
  }))
  return dialogRef
}

export default useDraggableDialog
