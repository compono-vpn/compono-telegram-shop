import { ApiError, api, type Words } from "@/lib/api"

let words: Words = {}

/** Loaded before the first screen, in the language the customer reads the bot in. */
export async function loadWords() {
  words = await api.words()
  document.documentElement.lang = words.language
}

export function w(name: string, values: Record<string, string | number> = {}) {
  return (words[name] ?? "").replace(/\{(\w+)\}/g, (_, key) => String(values[key] ?? ""))
}

export const errorText = (error: unknown) =>
  (error instanceof ApiError && w(error.message)) || w("network")
