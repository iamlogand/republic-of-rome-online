"use client"

import { ComponentType, useEffect, useRef, useState } from "react"
import toast from "react-hot-toast"

import AvailableAction from "@/classes/AvailableAction"
import PrivateGameState from "@/classes/PrivateGameState"
import PublicGameState from "@/classes/PublicGameState"
import { DraggableDialogHandle } from "@/components/elements/Dialog"
import getCSRFToken from "@/helpers/csrf"

import AdvancedVoteForm from "../AdvancedVoteForm"
import AttemptAssassinationForm from "../AttemptAssassinationForm"
import AttemptPersuasionForm from "../AttemptPersuasionForm"
import ContinuePersuasionForm from "../ContinuePersuasionForm"
import CounterBribeForm from "../CounterBribeForm"
import GenericFormContent from "../GenericForm"
import PlaySecretBodyguardForm from "../PlaySecretBodyguardForm"
import PressureKnightsForm from "../PressureKnightsForm"
import ProposeDeployingForcesForm from "../ProposeDeployingForcesForm"
import ProposeReplacingProconsulForm from "../ProposeReplacingProconsulForm"
import RedistributeTalentsForm from "../RedistributeTalentsForm"
import { ActionProps, ActionSelection, SetSelection } from "./types"

const customActionFormRegistry: Record<
  string,
  { Component: ComponentType<ActionProps> }
> = {
  "Advanced vote": { Component: AdvancedVoteForm },
  "Attempt assassination": { Component: AttemptAssassinationForm },
  "Attempt persuasion": { Component: AttemptPersuasionForm },
  "Continue persuasion": { Component: ContinuePersuasionForm },
  "Counter-bribe": { Component: CounterBribeForm },
  "Play secret bodyguard": { Component: PlaySecretBodyguardForm },
  "Propose deploying forces": { Component: ProposeDeployingForcesForm },
  "Propose replacing proconsul": { Component: ProposeReplacingProconsulForm },
  "Redistribute talents": { Component: RedistributeTalentsForm },
  "Pressure knight": { Component: PressureKnightsForm },
}

interface ActionWrapperProps {
  availableAction: AvailableAction
  publicGameState: PublicGameState
  privateGameState: PrivateGameState
  selection: ActionSelection
  setSelection: (newSelection: SetSelection) => void
  isExpanded?: boolean
  setIsExpanded?: (expanded: boolean) => void
  resetKey?: number
  onSubmitSuccess?: () => void
}

const ActionWrapper = ({
  availableAction,
  publicGameState,
  privateGameState,
  selection,
  setSelection,
  isExpanded,
  setIsExpanded,
  resetKey,
  onSubmitSuccess,
}: ActionWrapperProps) => {
  const entry = customActionFormRegistry[availableAction.base_name]
  const FormContent = entry?.Component ?? GenericFormContent
  const hasDialog = !!entry || availableAction.field_descriptors.length > 0
  const dialogRef = useRef<DraggableDialogHandle | null>(null)
  const suppressOpenEffect = useRef(false)
  const [feedback, setFeedback] = useState<string>("")
  const [loading, setLoading] = useState<boolean>(false)

  const openDialog = () => {
    suppressOpenEffect.current = true
    dialogRef.current?.open()
    setIsExpanded?.(true)
  }

  const closeDialog = () => {
    dialogRef.current?.close()
    setIsExpanded?.(false)
  }

  const handleDialogClose = () => {
    setIsExpanded?.(false)
  }

  useEffect(() => {
    if (!isExpanded) setFeedback("")
  }, [isExpanded])

  useEffect(() => {
    setFeedback("")
  }, [selection])

  useEffect(() => {
    if (isExpanded) {
      if (!suppressOpenEffect.current) {
        dialogRef.current?.open()
      }
      suppressOpenEffect.current = false
    }
  }, [isExpanded])

  const submit = async (payload: object): Promise<boolean> => {
    if (!publicGameState.game) return false
    setLoading(true)
    const csrfToken = getCSRFToken()
    const response = await fetch(
      `${process.env.NEXT_PUBLIC_BACKEND_ORIGIN}/api/games/${publicGameState.game.id}/submit-action/${availableAction.id}`,
      {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": csrfToken,
        },
        body: JSON.stringify(payload),
      },
    )
    setLoading(false)
    if (response.ok) {
      closeDialog()
      requestAnimationFrame(() => onSubmitSuccess?.())
      return true
    } else {
      const result = await response.json()
      if (result.message) {
        setFeedback(result.message)
      } else {
        toast.error("Action failed")
      }
      return false
    }
  }

  if (!hasDialog) {
    return (
      <form
        onSubmit={async (e) => {
          e.preventDefault()
          await submit(selection)
        }}
      >
        <button
          type="submit"
          disabled={loading}
          className="select-none rounded-md border border-blue-600 bg-white px-4 py-1 text-blue-600 hover:bg-blue-100"
        >
          {availableAction.name}
        </button>
      </form>
    )
  }

  return (
    <>
      <button
        type="button"
        onClick={openDialog}
        className="select-none rounded-md border border-blue-600 bg-white px-4 py-1 text-blue-600 hover:bg-blue-100"
      >
        {availableAction.name}...
      </button>

      <FormContent
        availableAction={availableAction}
        publicGameState={publicGameState}
        privateGameState={privateGameState}
        selection={selection}
        setSelection={setSelection}
        isExpanded={isExpanded}
        setIsExpanded={setIsExpanded}
        resetKey={resetKey}
        onSubmitSuccess={onSubmitSuccess}
        dialogRef={dialogRef}
        onDialogClose={handleDialogClose}
        onCancel={closeDialog}
        loading={loading}
        feedback={feedback}
        submit={submit}
      />
    </>
  )
}

export default ActionWrapper
