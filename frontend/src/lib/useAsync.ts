import { useCallback, useEffect, useRef, useState } from 'react'

/** Load data with `fn`, re-run on `deps`, and optionally poll while `pollWhile(data)` is true. */
export function useAsync<T>(
  fn: () => Promise<T>,
  deps: unknown[],
  pollWhile?: (data: T) => boolean,
  intervalMs = 1500,
) {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<Error | null>(null)
  const fnRef = useRef(fn)
  const pollRef = useRef(pollWhile)
  useEffect(() => {
    fnRef.current = fn
    pollRef.current = pollWhile
  })

  const load = useCallback(async () => {
    try {
      const result = await fnRef.current()
      setData(result)
      setError(null)
      return result
    } catch (e) {
      setError(e as Error)
      return null
    }
  }, [])

  useEffect(() => {
    let cancelled = false
    let timer: ReturnType<typeof setTimeout> | undefined
    const tick = async () => {
      const result = await load()
      if (!cancelled && result && pollRef.current?.(result)) timer = setTimeout(tick, intervalMs)
    }
    tick()
    return () => {
      cancelled = true
      clearTimeout(timer)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps)

  return { data, error, reload: load, setData }
}
