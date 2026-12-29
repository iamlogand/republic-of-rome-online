import { useEffect, useState } from "react"

const MIN_WIDTH = 1280
const MIN_HEIGHT = 720

const useIsViewportSupported = (): boolean => {
  const [supported, setSupported] = useState(
    typeof window !== "undefined"
      ? window.innerWidth >= MIN_WIDTH && window.innerHeight >= MIN_HEIGHT
      : true,
  )

  useEffect(() => {
    const onResize = () =>
      setSupported(
        window.innerWidth >= MIN_WIDTH && window.innerHeight >= MIN_HEIGHT,
      )
    window.addEventListener("resize", onResize)
    return () => window.removeEventListener("resize", onResize)
  }, [])

  return supported
}

export default useIsViewportSupported
