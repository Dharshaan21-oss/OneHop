import React from 'react'
import { vi } from 'vitest'
import { nav, routeParams } from './nav'

process.env.NEXT_PUBLIC_API_URL = 'http://localhost:8000/api'
process.env.RTL_SKIP_AUTO_CLEANUP = 'true'  // the workflow keeps ONE signed-in app mounted across steps
window.confirm = () => true
vi.mock('next/navigation', () => ({
  useRouter: () => ({ push: nav.push, replace: nav.push, back: () => {} }),
  usePathname: () => nav.path,
  useParams: () => routeParams(),
  useSearchParams: () => new URLSearchParams(nav.search),
}))
vi.mock('next/link', () => ({ default: ({ href, children, ...rest }: any) => <a href={href} {...rest} onClick={(e: any) => { e.preventDefault(); nav.push(href) }}>{children}</a> }))
vi.mock('next/dynamic', () => ({ default: () => () => <div data-testid="map-stub" /> }))  // Leaflet needs a real browser
