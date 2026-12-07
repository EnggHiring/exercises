import { afterEach, expect, test, vi } from 'vitest'
import { cleanup, render, screen } from '@testing-library/react'
import App from './App.tsx'

afterEach(() => { cleanup(); vi.restoreAllMocks() })

test('shows that the API is up', async () => {
  vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response(JSON.stringify({ status: 'ok' })))
  render(<App />)
  expect(await screen.findByText('The API is up.')).toBeTruthy()
})

test('says so when the API is down', async () => {
  vi.spyOn(globalThis, 'fetch').mockRejectedValue(new TypeError('fetch failed'))
  render(<App />)
  // Find things by their text, not just their role: once the page has more than one alert, findByRole('alert') fails.
  expect(await screen.findByText(/Can't reach the API/)).toBeTruthy()
})
