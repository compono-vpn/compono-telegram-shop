import "./index.css"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { WebApp } from "@/lib/telegram"
import { StrictMode } from "react"
import { createRoot } from "react-dom/client"
import { Toaster } from "sonner"
import { App } from "./App"
import { Failed } from "./components/ui"
import { api } from "./lib/api"
import { loadWords } from "./lib/words"

WebApp.ready()
WebApp.expand()
if (WebApp.isVersionAtLeast("6.1")) {
  WebApp.setHeaderColor("#141414")
  WebApp.setBackgroundColor("#141414")
}

const client = new QueryClient({ defaultOptions: { queries: { retry: 1, staleTime: 60_000 } } })

const root = createRoot(document.getElementById("root")!)

client.prefetchQuery({ queryKey: ["me"], queryFn: () => api.me(false) })
loadWords().then(
  () =>
    root.render(
      <StrictMode>
        <QueryClientProvider client={client}>
          <App />
          <Toaster theme="dark" position="top-center" />
        </QueryClientProvider>
      </StrictMode>,
    ),
  // Nothing is translated yet, so this one text is in two languages.
  () =>
    root.render(
      <Failed text="Нет связи. No connection." action="↻" retry={() => location.reload()} />,
    ),
)
