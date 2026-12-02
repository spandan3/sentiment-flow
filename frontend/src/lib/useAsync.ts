import { useCallback, useEffect, useRef, useState } from 'react'

/**
 * Load data with `fn`, re-run when `deps` change, and optionally poll while
 * `pollWhile(data)` is true. Responses for old deps are ignored, and data from
 * old deps is never returned for new ones.
 */
export function useAsync<T>(
  fn: () => Promise<T>,
  deps: unknown[],
  pollWhile?: (data: T) => boolean,
  intervalMs = 1500,
) {
  const key = JSON.stringify(deps)
  const [state, setState] = useState<{ key: string; data: T | null; error: Error | null }>({
    key,
    data: null,
    error: null,
  })
  const fnRef = useRef(fn)
  const pollRef = useRef(pollWhile)
  const keyRef = useRef(key)
  useEffect(() => {
    fnRef.current = fn
    pollRef.current = pollWhile
    keyRef.current = key
  })

  const load = useCallback(async (): Promise<T | null> => {
    const requestKey = keyRef.current
    try {
      const result = await fnRef.current()
      if (requestKey === keyRef.current) setState({ key: requestKey, data: result, error: null })
      return result
    } catch (e) {
      if (requestKey === keyRef.current) setState((s) => ({ ...s, key: requestKey, error: e as Error }))
      return null
    }
  }, [])

  useEffect(() => {
    let cancelled = false
    let timer: ReturnType<typeof setTimeout> | undefined
    keyRef.current = key
    const tick = async () => {
      const result = await load()
      if (!cancelled && result && pollRef.current?.(result)) timer = setTimeout(tick, intervalMs)
    }
    tick()
    return () => {
      cancelled = true
      clearTimeout(timer)
    }
  }, [key, load, intervalMs])

  const current = state.key === key
  const setData = useCallback((data: T) => setState({ key: keyRef.current, data, error: null }), [])
  return {
    data: current ? state.data : null,
    error: current ? state.error : null,
    reload: load,
    setData,
  }
}
