import sdk from "@twa-dev/sdk"

// The package is CommonJS, so the bundler hands over its exports object as the default import.
export const WebApp = (sdk as unknown as { default?: typeof sdk }).default ?? sdk
