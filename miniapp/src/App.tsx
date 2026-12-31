import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { WebApp } from "@/lib/telegram"
import { useEffect, useState } from "react"
import { toast } from "sonner"
import map from "@/assets/map.webp"
import {
  Button,
  Failed,
  Group,
  Heading,
  LinkRow,
  Loading,
  Options,
  Screen,
  Segments,
} from "@/components/ui"
import { api, type Choice, errorText, type Me, type Method, type Payment } from "@/lib/api"

type Page = "home" | "plans" | "methods" | "waiting" | "paid" | "devices"

const BACK: Partial<Record<Page, Page>> = {
  plans: "home",
  methods: "plans",
  waiting: "methods",
  devices: "home",
}
const FINAL = ["COMPLETED", "CANCELED", "FAILED", "REFUNDED"]

const subscriptionOf = (me?: Me) => JSON.stringify([me?.plan_id, me?.card])

const openLink = (url: string) =>
  url.startsWith("https://t.me/") ? WebApp.openTelegramLink(url) : WebApp.openLink(url)

function Hero({ card }: { card: Me["card"] }) {
  return (
    <header className="relative -mx-4 overflow-hidden px-4 pb-6 pt-24">
      <img
        src={map}
        alt=""
        className="absolute inset-0 size-full object-cover opacity-60 [mask-image:linear-gradient(#000_40%,transparent)]"
      />
      <div className="relative">
        {card.label && <p className="text-[17px] text-muted">{card.label}</p>}
        <h1 className="text-6xl font-extrabold leading-tight tracking-tighter">{card.big}</h1>
        {card.sub && <p className="text-[17px] text-muted">{card.sub}</p>}
      </div>
    </header>
  )
}

function Home({ me, go }: { me: Me; go: (page: Page) => void }) {
  const client = useQueryClient()
  const trial = useMutation({
    mutationFn: api.trial,
    onSuccess: async () => {
      await client.invalidateQueries({ queryKey: ["me"] })
      toast.success("Пробный период включён")
    },
    onError: (error) => toast.error(errorText(error)),
  })
  const invite = () =>
    me.invite &&
    WebApp.openTelegramLink(
      `https://t.me/share/url?url=${encodeURIComponent(me.invite.url)}&text=${encodeURIComponent(me.invite.text)}`,
    )

  const first = me.trial ? (
    <Button loading={trial.isPending} onClick={() => trial.mutate()}>
      Попробовать бесплатно
    </Button>
  ) : (
    me.buy && <Button onClick={() => go("plans")}>{me.buy}</Button>
  )

  return (
    <Screen footer={first}>
      <Hero card={me.card} />
      <div className="space-y-4">
        {(me.connect_url || me.has_devices || (me.trial && me.buy)) && (
          <Group>
            {me.connect_url && (
              <LinkRow onClick={() => openLink(me.connect_url)}>Подключить устройство</LinkRow>
            )}
            {me.has_devices && <LinkRow onClick={() => go("devices")}>Мои устройства</LinkRow>}
            {me.trial && me.buy && <LinkRow onClick={() => go("plans")}>Все тарифы</LinkRow>}
          </Group>
        )}
        <Group>
          {me.invite && <LinkRow onClick={invite}>Пригласить друга</LinkRow>}
          {me.proxy_url && (
            <LinkRow onClick={() => openLink(me.proxy_url)}>Прокси для Telegram</LinkRow>
          )}
          <LinkRow onClick={() => openLink(me.support_url)}>Поддержка</LinkRow>
        </Group>
      </div>
    </Screen>
  )
}

function Plans(props: {
  current: number | null
  choice: Choice | null
  choose: (choice: Choice) => void
  next: () => void
}) {
  const { data, error, refetch } = useQuery({ queryKey: ["plans"], queryFn: api.plans })
  if (error) return <Failed text={errorText(error)} retry={() => refetch()} />
  if (!data) return <Loading />
  const plans = data.plans
  if (!plans.length)
    return <Failed text="Тарифы сейчас недоступны" retry={() => refetch()} />

  const plan =
    plans.find((p) => p.id === props.choice?.plan_id) ??
    plans.find((p) => p.id === props.current) ??
    plans[0]
  const duration =
    plan.durations.find((d) => d.days === props.choice?.days) ?? plan.durations[0]
  const choose = (plan_id: number, days: number) => props.choose({ plan_id, days })

  return (
    <Screen
      footer={
        <Button
          onClick={() => {
            choose(plan.id, duration.days)
            props.next()
          }}
        >
          Дальше · {duration.price}
        </Button>
      }
    >
      <Heading>Тариф</Heading>
      <Segments
        label="Тариф"
        value={String(plan.id)}
        options={plans.map((p) => ({ value: String(p.id), title: p.title }))}
        onChange={(id) => choose(Number(id), duration.days)}
      />
      <p className="mt-3 text-[15px] text-muted">{plan.limits}</p>
      {props.current && !plans.some((p) => p.id === props.current) && (
        <p className="mt-3 text-[15px]">Ваш тариф больше не продаётся, выберите другой.</p>
      )}
      {plan.changes && <ChangeWarning />}
      <Heading>Срок</Heading>
      <Options
        label="Срок"
        value={String(duration.days)}
        options={plan.durations.map((d) => ({
          value: String(d.days),
          title: d.period,
          sub: [d.monthly, d.discount > 0 && `скидка ${d.discount}%`].filter(Boolean).join(", "),
          price: d.price,
        }))}
        onChange={(days) => choose(plan.id, Number(days))}
      />
    </Screen>
  )
}

const ChangeWarning = () => (
  <p className="mt-3 text-[15px] text-muted">
    Текущая подписка будет заменена выбранной без пересчёта оставшегося срока.
  </p>
)

function Methods({ choice, onPay }: { choice: Choice; onPay: (payment: Payment) => void }) {
  const [picked, setPicked] = useState("")
  const { data, error, refetch } = useQuery({
    queryKey: ["methods", choice.plan_id, choice.days],
    queryFn: () => api.methods(choice),
  })
  const pay = useMutation({
    mutationFn: (method: Method) =>
      api.pay({ ...choice, method: method.id, price: method.price }),
    onSuccess: onPay,
    onError: (error) => {
      toast.error(errorText(error))
      refetch()
    },
  })
  if (error) return <Failed text={errorText(error)} retry={() => refetch()} />
  if (!data) return <Loading />
  const method = data.methods.find((m) => m.id === picked) ?? data.methods[0]
  if (!method) return <Failed text="Оплата сейчас недоступна" retry={() => refetch()} />
  if (method.free)
    return <Failed text="Эта покупка бесплатна для вас, оформите её в боте" action="Открыть бота" retry={WebApp.close} />

  return (
    <Screen
      footer={
        <Button loading={pay.isPending} onClick={() => pay.mutate(method)}>
          Оплатить {method.price}
        </Button>
      }
    >
      <p className="pt-10 text-[17px] text-muted">{data.title}</p>
      <h1 className="text-6xl font-extrabold leading-tight tracking-tighter">{method.price}</h1>
      {data.changes && (
        <ChangeWarning />
      )}
      <Heading>Способ оплаты</Heading>
      <Options
        label="Способ оплаты"
        value={method.id}
        options={data.methods.map((m) => ({ value: m.id, title: m.title, sub: m.sub, price: m.price }))}
        onChange={setPicked}
      />
      {method.crypto && (
        <p className="mt-3 text-[15px] text-muted">
          Отправьте ровно ту сумму, что указана на странице оплаты, и в той же сети. Страница оплаты
          закрывается через час после создания.
        </p>
      )}
    </Screen>
  )
}

function Waiting(props: { open: () => void }) {
  return (
    <Screen footer={<Button onClick={props.open}>Открыть оплату ещё раз</Button>}>
      <div className="flex min-h-[60dvh] flex-col items-center justify-center text-center" role="status">
        <h1 className="text-3xl font-bold">Ждём оплату</h1>
        <p className="mt-2 text-[17px] text-muted">
          Бот тоже напишет, когда оплата придёт.
        </p>
      </div>
    </Screen>
  )
}

const launch = (payment: Payment, onCancel: () => void) =>
  payment.invoice
    ? WebApp.openInvoice(payment.url, (status) => {
        if (status === "cancelled" || status === "failed") onCancel()
      })
    : openLink(payment.url)

function Paid({ me, ready, home }: { me: Me; ready: boolean; home: () => void }) {
  return (
    <Screen
      footer={
        <Button onClick={() => (me.connect_url ? openLink(me.connect_url) : home())}>
          {me.connect_url ? "Подключить устройство" : "На главную"}
        </Button>
      }
    >
      <div className="flex min-h-[60dvh] flex-col items-center justify-center text-center">
        <h1 className="text-5xl font-extrabold tracking-tight">Оплачено</h1>
        {ready && (
          <p className="mt-2 text-[17px] text-muted">
            {[me.card.label, me.card.big].filter(Boolean).join(", ")}
          </p>
        )}
      </div>
    </Screen>
  )
}

function DevicesPage() {
  const client = useQueryClient()
  const { data, error, refetch } = useQuery({ queryKey: ["devices"], queryFn: api.devices })
  const remove = useMutation({
    mutationFn: api.removeDevice,
    onSettled: () => client.invalidateQueries({ queryKey: ["devices"] }),
    onError: (error) => toast.error(errorText(error)),
  })
  if (error) return <Failed text={errorText(error)} retry={() => refetch()} />
  if (!data) return <Loading />
  return (
    <Screen>
      <Heading>
        Устройства {data.devices.length} из {data.limit}
      </Heading>
      {data.devices.length ? (
        <Group>
          {data.devices.map((device) => (
            <div key={device.id} className="flex min-h-15 items-center gap-3 pl-4">
              <span className="min-w-0 flex-1 truncate text-[17px]">
                {device.title}
                {device.sub && <span className="block text-sm text-muted">{device.sub}</span>}
              </span>
              <button
                type="button"
                disabled={remove.isPending}
                onClick={() =>
                  WebApp.showConfirm(`Отключить ${device.title}?`, (yes) => {
                    if (yes) remove.mutate(device.id)
                  })
                }
                className="h-15 px-4 text-[15px] text-primary active:opacity-70 disabled:opacity-50"
              >
                Отключить
              </button>
            </div>
          ))}
        </Group>
      ) : (
        <p className="text-[17px] text-muted">Пока ни одного устройства</p>
      )}
    </Screen>
  )
}

export function App() {
  const client = useQueryClient()
  const [page, setPage] = useState<Page>("home")
  const [choice, setChoice] = useState<Choice | null>(null)
  const [payment, setPayment] = useState<Payment | null>(null)
  const [before, setBefore] = useState("")
  const me = useQuery({
    queryKey: ["me"],
    queryFn: () => api.me(page === "paid"),
    // Billing opens the subscription a moment after the payment completes.
    refetchInterval: ({ state }) =>
      page === "paid" && subscriptionOf(state.data) === before ? 3000 : false,
  })
  // Runs on every screen, so a payment made after "back" is noticed too.
  const paying = useQuery({
    queryKey: ["payment", payment?.id],
    queryFn: () => api.payment(payment!.id),
    enabled: payment !== null,
    refetchInterval: page === "waiting" ? 3000 : 8000,
    staleTime: 0,
  })
  const status = payment ? paying.data?.status : undefined

  const go = (next: Page) => {
    window.scrollTo(0, 0)
    setPage(next)
  }

  useEffect(() => {
    const back = BACK[page]
    if (!back) {
      WebApp.BackButton.hide()
      return
    }
    const onBack = () => go(back)
    WebApp.BackButton.show()
    WebApp.BackButton.onClick(onBack)
    return () => void WebApp.BackButton.offClick(onBack)
  }, [page])

  useEffect(() => {
    if (!status || !FINAL.includes(status)) return
    setPayment(null)
    if (status === "COMPLETED") {
      client.removeQueries({ queryKey: ["plans"] })
      client.removeQueries({ queryKey: ["methods"] })
      go("paid")
      client.invalidateQueries({ queryKey: ["me"] })
    } else if (page === "waiting") {
      toast.error("Оплата не завершена, попробуйте ещё раз")
      go("methods")
    }
  }, [status, page, client])

  if (me.error && !me.data) return <Failed text={errorText(me.error)} retry={() => me.refetch()} />
  if (!me.data) return <Loading />

  if (page === "plans")
    return (
      <Plans
        current={me.data.plan_id}
        choice={choice}
        choose={setChoice}
        next={() => go("methods")}
      />
    )
  if (page === "methods" && choice)
    return (
      <Methods
        choice={choice}
        onPay={(created) => {
          setPayment(created)
          setBefore(subscriptionOf(me.data))
          launch(created, () => go("methods"))
          go("waiting")
        }}
      />
    )
  if (page === "waiting" && payment) return <Waiting open={() => launch(payment, () => go("methods"))} />
  if (page === "paid") return <Paid me={me.data} ready={subscriptionOf(me.data) !== before} home={() => go("home")} />
  if (page === "devices") return <DevicesPage />
  return <Home me={me.data} go={go} />
}
