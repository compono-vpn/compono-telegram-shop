import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { WebApp } from "@/lib/telegram"
import { QRCodeSVG } from "qrcode.react"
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
import { api, type Choice, type Me, type Method, type Payment } from "@/lib/api"
import { copyText } from "@/lib/utils"
import { errorText, w } from "@/lib/words"

type Page = "home" | "plans" | "methods" | "waiting" | "paid" | "devices" | "connect"

const BACK: Partial<Record<Page, Page>> = {
  plans: "home",
  methods: "plans",
  waiting: "methods",
  devices: "home",
  connect: "home",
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
        <h1
          className={`${card.big.length > 11 ? "text-5xl" : "text-6xl"} font-extrabold leading-tight tracking-tighter`}
        >
          {card.big}
        </h1>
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
      toast.success(w("trial_on"))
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
      {w("trial")}
    </Button>
  ) : (
    me.buy && <Button onClick={() => go("plans")}>{me.buy}</Button>
  )
  const connect = () => openLink(me.connect_url)
  const connectFirst = me.connect_first && me.connect_url

  return (
    <Screen footer={connectFirst ? <Button onClick={connect}>{me.connect_label}</Button> : first}>
      <Hero card={me.card} />
      <div className="space-y-4">
        {(me.connect_url || me.has_devices || (me.trial && me.buy)) && (
          <Group>
            {me.connect_url && !connectFirst && (
              <LinkRow onClick={me.connect_more ? () => go("connect") : connect}>
                {me.connect_label}
              </LinkRow>
            )}
            {connectFirst && me.buy && <LinkRow onClick={() => go("plans")}>{me.buy}</LinkRow>}
            {me.has_devices && <LinkRow onClick={() => go("devices")}>{w("devices")}</LinkRow>}
            {me.trial && me.buy && <LinkRow onClick={() => go("plans")}>{w("plans")}</LinkRow>}
          </Group>
        )}
        <Group>
          {me.invite && <LinkRow onClick={invite}>{w("invite")}</LinkRow>}
          {me.proxy_url && (
            <LinkRow onClick={() => openLink(me.proxy_url)}>{w("proxy")}</LinkRow>
          )}
          <LinkRow onClick={() => openLink(me.support_url)}>{w("support")}</LinkRow>
        </Group>
      </div>
    </Screen>
  )
}

function Plans(props: {
  current: number | null
  outOfTraffic: boolean
  choice: Choice | null
  choose: (choice: Choice) => void
  next: () => void
}) {
  const { data, error, refetch } = useQuery({ queryKey: ["plans"], queryFn: api.plans })
  if (error) return <Failed text={errorText(error)} retry={() => refetch()} />
  if (!data) return <Loading />
  const plans = data.plans
  if (!plans.length)
    return <Failed text={w("plans_unavailable")} retry={() => refetch()} />

  const own = plans.findIndex((p) => p.id === props.current)
  const plan =
    plans.find((p) => p.id === props.choice?.plan_id) ??
    (props.outOfTraffic ? plans[own + 1] : undefined) ??
    plans[own] ??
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
          {w("next", { price: duration.price })}
        </Button>
      }
    >
      <Heading>{w("plan")}</Heading>
      <Segments
        label={w("plan")}
        value={String(plan.id)}
        options={plans.map((p) => ({ value: String(p.id), title: p.title }))}
        onChange={(id) => choose(Number(id), duration.days)}
      />
      <p className="mt-3 text-[15px] text-muted">{plan.limits}</p>
      {props.current && !plans.some((p) => p.id === props.current) && (
        <p className="mt-3 text-[15px]">{w("plan_gone")}</p>
      )}
      {plan.change_note && <Note text={plan.change_note} />}
      <Heading>{w("period")}</Heading>
      <Options
        label={w("period")}
        value={String(duration.days)}
        options={plan.durations.map((d) => ({
          value: String(d.days),
          title: d.period,
          sub: [d.monthly, d.discount > 0 && w("discount", { percent: d.discount })].filter(Boolean).join(", "),
          price: d.price,
        }))}
        onChange={(days) => choose(plan.id, Number(days))}
      />
    </Screen>
  )
}

const Note = ({ text }: { text: string }) => <p className="mt-3 text-[15px] text-muted">{text}</p>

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
  if (!method) return <Failed text={w("methods_unavailable")} retry={() => refetch()} />
  if (method.free)
    return <Failed text={w("free_in_bot")} action={w("open_bot")} retry={WebApp.close} />

  return (
    <Screen
      footer={
        <Button loading={pay.isPending} onClick={() => pay.mutate(method)}>
          {w("pay", { price: method.price })}
        </Button>
      }
    >
      <p className="pt-10 text-[17px] text-muted">{data.title}</p>
      <h1 className="text-6xl font-extrabold leading-tight tracking-tighter">{method.price}</h1>
      {data.change_note && <Note text={data.change_note} />}
      <Heading>{w("method")}</Heading>
      <Options
        label={w("method")}
        value={method.id}
        options={data.methods.map((m) => ({ value: m.id, title: m.title, sub: m.sub, price: m.price }))}
        onChange={setPicked}
      />
      {method.crypto && (
        <p className="mt-3 text-[15px] text-muted">
          {w("crypto_note")}
        </p>
      )}
    </Screen>
  )
}

function Waiting(props: { open: () => void }) {
  return (
    <Screen footer={<Button onClick={props.open}>{w("open_payment")}</Button>}>
      <div className="flex min-h-[60dvh] flex-col items-center justify-center text-center" role="status">
        <h1 className="text-3xl font-bold">{w("waiting")}</h1>
        <p className="mt-2 text-[17px] text-muted">
          {w("waiting_note")}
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
  const connect = ready && me.connect_first && me.connect_url
  return (
    <Screen
      footer={
        connect ? (
          <div className="space-y-2">
            <Button onClick={() => openLink(connect)}>{me.connect_label}</Button>
            <Button onClick={home} className="bg-card text-foreground">
              {w("home")}
            </Button>
          </div>
        ) : (
          <Button onClick={home}>{w("home")}</Button>
        )
      }
    >
      <div className="flex min-h-[60dvh] flex-col items-center justify-center text-center">
        <h1 className="text-5xl font-extrabold tracking-tight">{w("paid")}</h1>
        <p className="mt-2 text-[17px] text-muted">
          {ready ? me.card.label : w("turning_on")}
        </p>
        {connect && <p className="mt-1 text-[17px] text-muted">{w("connect_left")}</p>}
      </div>
    </Screen>
  )
}

function ConnectPage({ url }: { url: string }) {
  const copy = async () => {
    if (await copyText(url)) toast.success(w("link_copied"))
    else WebApp.showAlert(url)
  }
  return (
    <Screen footer={<Button onClick={copy}>{w("copy_link")}</Button>}>
      <Heading>{w("connect_more")}</Heading>
      <p className="text-[17px] text-muted">{w("other_device")}</p>
      <div className="mx-auto my-6 w-fit rounded-2xl bg-white p-4">
        <QRCodeSVG value={url} size={232} level="M" title={w("connect_more")} />
      </div>
      <Group>
        <LinkRow onClick={() => openLink(url)}>{w("this_device")}</LinkRow>
      </Group>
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
        {w("devices_count", { used: data.devices.length, limit: data.limit })}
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
                  WebApp.showConfirm(w("disconnect_ask", { device: device.title }), (yes) => {
                    if (yes) remove.mutate(device.id)
                  })
                }
                className="h-15 px-4 text-[15px] text-primary active:opacity-70 disabled:opacity-50"
              >
                {w("disconnect")}
              </button>
            </div>
          ))}
        </Group>
      ) : (
        <p className="text-[17px] text-muted">{w("devices_empty")}</p>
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
      toast.error(w("not_paid"))
      go("methods")
    }
  }, [status, page, client])

  // The subscription can end while the code is on the screen.
  useEffect(() => {
    if (page === "connect" && me.data?.connect_url === "") go("home")
  }, [page, me.data])

  if (me.error && !me.data) return <Failed text={errorText(me.error)} retry={() => me.refetch()} />
  if (!me.data) return <Loading />

  if (page === "plans")
    return (
      <Plans
        current={me.data.plan_id}
        outOfTraffic={me.data.out_of_traffic}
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
  if (page === "connect" && me.data.connect_url) return <ConnectPage url={me.data.connect_url} />
  return <Home me={me.data} go={go} />
}
