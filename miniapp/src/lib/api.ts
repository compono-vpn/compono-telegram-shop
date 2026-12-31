import { WebApp } from "@/lib/telegram"

export type Card = { label: string; big: string; sub: string }
export type Me = {
  card: Card
  trial: boolean
  buy: string
  plan_id: number | null
  out_of_traffic: boolean
  connect_url: string
  connect_label: string
  connect_first: boolean
  has_devices: boolean
  proxy_url: string
  support_url: string
  invite: { url: string; text: string } | null
}
export type Duration = {
  days: number
  period: string
  price: string
  monthly: string
  discount: number
}
export type Plan = {
  id: number
  title: string
  limits: string
  change_note: string
  durations: Duration[]
}
export type Method = {
  id: string
  title: string
  sub: string
  price: string
  crypto: boolean
  free: boolean
}
export type Methods = { title: string; change_note: string; methods: Method[] }
export type Choice = { plan_id: number; days: number }
export type Payment = { id: string; url: string; invoice: boolean }
export type Device = { id: string; title: string; sub: string | null }
export type Devices = { limit: number; devices: Device[] }

export class ApiError extends Error {}

async function call<T>(method: string, path: string, body?: unknown): Promise<T> {
  const response = await fetch(`${import.meta.env.BASE_URL}${path}`, {
    method,
    headers: {
      Authorization: `tma ${WebApp.initData}`,
      ...(body ? { "Content-Type": "application/json" } : {}),
    },
    body: body ? JSON.stringify(body) : undefined,
    signal: AbortSignal.timeout(30_000),
  })
  const data = await response.json().catch(() => ({}))
  if (!response.ok) throw new ApiError(typeof data.detail === "string" ? data.detail : "error")
  return data as T
}

export const api = {
  me: (again: boolean) => call<Me>("GET", again ? "me?again=true" : "me"),
  plans: () => call<{ plans: Plan[] }>("GET", "plans"),
  methods: (choice: Choice) => call<Methods>("POST", "methods", choice),
  pay: (choice: Choice & { method: string; price: string }) => call<Payment>("POST", "pay", choice),
  payment: (id: string) => call<{ status: string }>("GET", `payments/${id}`),
  trial: () => call<{ ok: boolean }>("POST", "trial"),
  devices: () => call<Devices>("GET", "devices"),
  removeDevice: (id: string) =>
    call<{ ok: boolean }>("DELETE", `devices/${encodeURIComponent(id)}`),
}

const TEXTS: Record<string, string> = {
  start_the_bot: "Сначала нажмите «Старт» в боте",
  closed: "Приложение пока закрыто, всё работает в боте",
  purchases_closed: "Покупка сейчас недоступна",
  plan_not_offered: "Этот тариф больше не продаётся",
  method_not_offered: "Этот способ оплаты сейчас недоступен",
  payment_failed: "Не получилось создать платёж, попробуйте ещё раз",
  free_in_bot: "Эта покупка бесплатна для вас, оформите её в боте",
  price_changed: "Цена изменилась, проверьте её и нажмите ещё раз",
  trial_used: "Пробный период уже был использован",
  trial_unavailable: "Пробный период сейчас недоступен",
  expired: "Закройте приложение и откройте его снова",
  unauthorized: "Откройте приложение из бота",
}

export const errorText = (error: unknown) =>
  (error instanceof ApiError && TEXTS[error.message]) ||
  "Нет связи, проверьте интернет и попробуйте ещё раз"
