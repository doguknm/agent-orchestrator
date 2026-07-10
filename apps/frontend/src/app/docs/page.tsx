import { DocsPage } from "@/components/docs/DocsPage"

export const metadata = { title: "Documentation — myProjectTeam" }

export default function DocsRoute() {
  return (
    <main className="min-h-screen bg-background py-8">
      <DocsPage />
    </main>
  )
}
