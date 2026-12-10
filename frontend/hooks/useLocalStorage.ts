import { useCallback, useRef, useState } from "react"

const useLocalStorage = <T>(key: string) => {
  const storageAvailable = useRef(true)

  const [value, setValue] = useState<T | null>(() => {
    try {
      if (typeof localStorage === "undefined") return null
      const raw = localStorage.getItem(key)
      if (raw === null) return null
      return JSON.parse(raw) as T
    } catch (error) {
      console.warn(
        `localStorage unavailable for key "${key}", falling back to in-memory state`,
        error,
      )
      storageAvailable.current = false
      return null
    }
  })

  const readStorage = useCallback((): T | null => {
    try {
      const raw = localStorage.getItem(key)
      if (raw === null) return null
      return JSON.parse(raw) as T
    } catch {
      return null
    }
  }, [key])

  const set = useCallback(
    (next: T | ((current: T | null) => T)) => {
      const resolved =
        typeof next === "function"
          ? (next as (current: T | null) => T)(
              storageAvailable.current ? readStorage() : value,
            )
          : next
      setValue(resolved)
      if (!storageAvailable.current) return
      try {
        localStorage.setItem(key, JSON.stringify(resolved))
      } catch (error) {
        console.warn(
          `localStorage write failed for key "${key}", falling back to in-memory state`,
          error,
        )
        storageAvailable.current = false
      }
    },
    [key, readStorage, value],
  )

  const remove = useCallback(() => {
    setValue(null)
    if (!storageAvailable.current) return
    try {
      localStorage.removeItem(key)
    } catch (error) {
      console.warn(
        `localStorage remove failed for key "${key}", falling back to in-memory state`,
        error,
      )
      storageAvailable.current = false
    }
  }, [key])

  return { value, set, remove }
}

export default useLocalStorage
