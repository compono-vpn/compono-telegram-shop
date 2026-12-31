import { Button as BaseButton } from "@base-ui/react/button"
import { Radio } from "@base-ui/react/radio"
import { RadioGroup } from "@base-ui/react/radio-group"
import { ChevronRight, LoaderCircle } from "lucide-react"
import type { ComponentProps, ReactNode } from "react"
import { cn } from "@/lib/utils"
import { w } from "@/lib/words"

export function Button({
  loading,
  className,
  children,
  disabled,
  ...props
}: ComponentProps<typeof BaseButton> & { loading?: boolean }) {
  return (
    <BaseButton
      disabled={disabled || loading}
      aria-busy={loading}
      className={cn(
        "flex h-14 w-full items-center justify-center rounded-2xl bg-primary px-4 text-[17px] font-semibold text-primary-foreground transition-opacity active:opacity-80 disabled:opacity-60",
        className,
      )}
      {...props}
    >
      {loading ? <LoaderCircle className="size-6 animate-spin" aria-label={w("loading")} /> : children}
    </BaseButton>
  )
}

export function Group({ children }: { children: ReactNode }) {
  return <div className="divide-y divide-border overflow-hidden rounded-2xl bg-card">{children}</div>
}

export function LinkRow({ children, onClick }: { children: ReactNode; onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="flex min-h-14 w-full items-center justify-between px-4 text-left text-[17px] active:bg-white/5"
    >
      {children}
      <ChevronRight className="size-5 shrink-0 text-muted" aria-hidden />
    </button>
  )
}

export type Option = { value: string; title: string; sub?: string; price: string }

export function Options(props: {
  label: string
  value: string
  options: Option[]
  onChange: (value: string) => void
}) {
  return (
    <RadioGroup
      aria-label={props.label}
      value={props.value}
      onValueChange={(value) => props.onChange(value as string)}
      className="divide-y divide-border overflow-hidden rounded-2xl bg-card"
    >
      {props.options.map((option) => (
        <label
          key={option.value}
          className="flex min-h-15 cursor-pointer items-center gap-3.5 px-4 py-2 active:bg-white/5"
        >
          <Radio.Root
            value={option.value}
            className="flex size-6 shrink-0 items-center justify-center rounded-full border-2 border-[#6b6b6b] data-checked:border-primary data-checked:bg-primary"
          >
            <Radio.Indicator className="size-2.5 rounded-full bg-primary-foreground" />
          </Radio.Root>
          <span className="flex-1 text-[17px] leading-tight">
            {option.title}
            {option.sub && <span className="mt-0.5 block text-sm text-muted">{option.sub}</span>}
          </span>
          <span className="text-[17px] font-semibold tabular-nums">{option.price}</span>
        </label>
      ))}
    </RadioGroup>
  )
}

export function Segments(props: {
  label: string
  value: string
  options: { value: string; title: string }[]
  onChange: (value: string) => void
}) {
  return (
    <RadioGroup
      aria-label={props.label}
      value={props.value}
      onValueChange={(value) => props.onChange(value as string)}
      className="flex rounded-2xl bg-card p-1"
    >
      {props.options.map((option) => (
        <Radio.Root
          key={option.value}
          value={option.value}
          className="flex h-11 min-w-0 flex-1 cursor-pointer items-center justify-center rounded-xl px-1 text-[15px] font-medium text-muted data-checked:bg-foreground data-checked:font-semibold data-checked:text-primary-foreground"
        >
          <span className="truncate">{option.title}</span>
        </Radio.Root>
      ))}
    </RadioGroup>
  )
}

export const Heading = ({ children }: { children: ReactNode }) => (
  <h2 className="mb-2.5 mt-7 text-xl font-semibold">{children}</h2>
)

export function Screen({ children, footer }: { children: ReactNode; footer?: ReactNode }) {
  return (
    <div className="mx-auto flex min-h-dvh max-w-lg flex-col">
      <main className="flex-1 px-4 pb-6">{children}</main>
      {footer && (
        <footer className="sticky bottom-0 bg-background px-4 pb-[max(1rem,env(safe-area-inset-bottom))] pt-3">
          {footer}
        </footer>
      )}
    </div>
  )
}

export function Loading() {
  return (
    <div className="flex min-h-dvh items-center justify-center" role="status">
      <LoaderCircle className="size-8 animate-spin text-muted" aria-label={w("loading")} />
    </div>
  )
}

export function Failed(props: { text: string; action?: string; retry: () => void }) {
  return (
    <div className="flex min-h-dvh flex-col items-center justify-center gap-6 px-8 text-center">
      <p className="text-lg">{props.text}</p>
      <Button onClick={props.retry} className="max-w-60">
        {props.action ?? w("retry")}
      </Button>
    </div>
  )
}
