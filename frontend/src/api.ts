import { useQuery } from '@tanstack/react-query'
import { createContext, useContext } from 'react'

import { type Models, type Page, type Params, request, url } from './transport'

export * from './transport'

export const Release = createContext<Models>({ snapshot: '', models: [], reference: '' })
export const useRelease = () => useContext(Release)
export function useData<T>(path: string, params: Params = {}, enabled = true) {
  const { snapshot } = useRelease()
  const endpoint = url(path, params)
  return useQuery({
    queryKey: [snapshot, endpoint],
    enabled,
    queryFn: ({ signal }) => request<T>(endpoint, signal, undefined, snapshot)
  })
}

// Complete bounded study collections. Never use this for the product catalog.
export function useStudy<T>(path: string, params: Params = {}, enabled = true) {
  const { snapshot } = useRelease()
  return useQuery({
    queryKey: [snapshot, 'study', path, params],
    enabled,
    queryFn: async ({ signal }) => {
      const rows: T[] = []
      for (let offset = 0; offset < 1000; offset += 100) {
        const page = await request<Page<T>>(url(path, { ...params, limit: 100, offset }), signal, undefined, snapshot)
        rows.push(...page.items)
        if (!page.has_more) return rows
      }
      throw new Error('The study exceeds the supported page count.')
    }
  })
}
