import React, { useEffect, useRef, useState } from "react"

import { DraggableDialogHandle } from "@/components/DraggableDialog"
import {
  ActionSelection,
  SetSelection,
} from "@/components/actionForms/meta/types"

export function FormWrapper({
  children,
}: {
  children: (props: {
    selection: ActionSelection
    setSelection: (update: SetSelection) => void
    dialogRef: React.RefObject<DraggableDialogHandle | null>
    onDialogClose: () => void
    onCancel: () => void
    loading: boolean
    feedback: string
    submit: (payload: object) => Promise<boolean>
  }) => React.ReactNode
}) {
  const [selection, setSelectionState] = useState<ActionSelection>({})
  const dialogRef = useRef<DraggableDialogHandle | null>(null)
  const setSelection = (update: SetSelection) => {
    setSelectionState((prev) =>
      typeof update === "function" ? update(prev) : update,
    )
  }
  useEffect(() => {
    dialogRef.current?.open()
  }, [])
  return (
    <>
      {children({
        selection,
        setSelection,
        dialogRef,
        onDialogClose: () => {},
        onCancel: () => {},
        loading: false,
        feedback: "",
        submit: async () => false,
      })}
    </>
  )
}
