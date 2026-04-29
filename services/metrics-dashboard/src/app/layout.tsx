import './globals.css'
import type { Metadata } from 'next'

export const metadata: Metadata = {
  title: 'Alpha Desk - Metrics',
  description: 'Baseline Strategy Performance Metrics',
}

export default function RootLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  )
} 