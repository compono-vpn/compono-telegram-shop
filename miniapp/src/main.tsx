import "./index.css"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { WebApp } from "@/lib/telegram"
import { StrictMode } from "react"
import { createRoot } from "react-dom/client"
import { Toaster } from "sonner"
import { App } from "./App"

WebApp.ready()
WebApp.expand()
if (WebApp.isVersionAtLeast("6.1")) {
  WebApp.setHeaderColor("#141414")
  WebApp.setBackgroundColor("#141414")
}

const client = new QueryClient({ defaultOptions: { queries: { retry: 1, staleTime: 60_000 } } })

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={client}>
      <App />
      <Toaster theme="dark" position="top-center" />
    </QueryClientProvider>
  </StrictMode>,
)
