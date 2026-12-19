import React from "react"

import AvailableAction from "@/classes/AvailableAction"
import PrivateGameState from "@/classes/PrivateGameState"
import PublicGameState from "@/classes/PublicGameState"
import { DraggableDialogHandle } from "@/components/elements/Dialog"

export type ActionSelection = {
  [key: string]:
    | string
    | number
    | (string | number)[]
    | boolean
    | { [id: string]: number }
    | { [id: string]: { [key: string]: string | number } }
}

export type SetSelection =
  | ActionSelection
  | ((prev: ActionSelection | undefined) => ActionSelection)

export interface ActionProps {
  availableAction: AvailableAction
  publicGameState: PublicGameState
  privateGameState: PrivateGameState
  selection: ActionSelection
  setSelection: (newSelection: SetSelection) => void
  isExpanded?: boolean
  setIsExpanded?: (expanded: boolean) => void
  resetKey?: number
  onSubmitSuccess?: () => void
  dialogRef: React.RefObject<DraggableDialogHandle | null>
  onDialogClose: () => void
  onCancel: () => void
  loading: boolean
  feedback: string
  submit: (payload: object) => Promise<boolean>
}
