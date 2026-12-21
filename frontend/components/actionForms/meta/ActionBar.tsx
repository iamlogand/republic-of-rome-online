"use client"

import AvailableAction from "@/classes/AvailableAction"
import PrivateGameState from "@/classes/PrivateGameState"
import PublicGameState from "@/classes/PublicGameState"
import ActionWrapper from "./ActionWrapper"
import { ActionSelection, SetSelection } from "./types"

type UpdateSelection = (
  id: string,
  newSelection:
    | ActionSelection
    | ((prev: ActionSelection | undefined) => ActionSelection),
) => void

const EMPTY_SELECTION: ActionSelection = {}

interface ActionBarProps {
  privateGameState: PrivateGameState
  publicGameState: PublicGameState
  selectionMap: Record<string, ActionSelection>
  updateSelection: UpdateSelection
  expandedActionId: string | null
  setExpandedActionId: (id: string | null) => void
  actionResetKey: number
  onSubmitSuccess: (id: string) => void
}

const ActionBar = ({
  privateGameState,
  publicGameState,
  selectionMap,
  updateSelection,
  expandedActionId,
  setExpandedActionId,
  actionResetKey,
  onSubmitSuccess,
}: ActionBarProps) => {
  if (privateGameState.availableActions.length === 0) return null

  return (
    <div className="flex shrink-0 flex-col gap-4 border-t border-neutral-300 px-10 py-6">
      <div className="flex flex-wrap gap-x-4 gap-y-2">
        {privateGameState.availableActions
          .sort((a, b) => a.position - b.position)
          .map((availableAction: AvailableAction) => {
            const id = availableAction.identifier
            return (
              <ActionWrapper
                key={id}
                availableAction={availableAction}
                publicGameState={publicGameState}
                privateGameState={privateGameState}
                selection={selectionMap[id] ?? EMPTY_SELECTION}
                setSelection={(newSelection: SetSelection) =>
                  updateSelection(id, newSelection)
                }
                isExpanded={expandedActionId === id}
                setIsExpanded={(expanded: boolean) =>
                  setExpandedActionId(expanded ? id : null)
                }
                resetKey={actionResetKey}
                onSubmitSuccess={() => onSubmitSuccess(id)}
              />
            )
          })}
      </div>
    </div>
  )
}

export default ActionBar
