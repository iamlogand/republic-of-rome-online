"use client"

import { useState } from "react"

interface AccordionItem {
  label: React.ReactNode
  content: React.ReactNode
}

interface AccordionProps {
  items: AccordionItem[]
}

const Accordion = ({ items }: AccordionProps) => {
  const [openIndex, setOpenIndex] = useState<number | null>(null)

  return (
    <div className="flex flex-col gap-2">
      {items.map((item, index) => {
        const isOpen = openIndex === index
        const panelId = `accordion-panel-${index}`
        const triggerId = `accordion-trigger-${index}`
        return (
          <div key={index}>
            <button
              id={triggerId}
              type="button"
              aria-expanded={isOpen}
              aria-controls={panelId}
              className="mt-1 flex items-center gap-1 text-blue-600"
              onClick={() => setOpenIndex(isOpen ? null : index)}
            >
              <div className="w-4 select-none text-xs">
                {isOpen ? "▼" : "▶"}
              </div>
              <div>{item.label}</div>
            </button>
            {isOpen && (
              <div
                id={panelId}
                role="region"
                aria-labelledby={triggerId}
                className="mt-1"
              >
                {item.content}
              </div>
            )}
          </div>
        )
      })}
    </div>
  )
}

export default Accordion
