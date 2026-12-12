// The chat's model and the e2e agent both use Claude.
export const skip = process.env.ANTHROPIC_API_KEY ? false : "set ANTHROPIC_API_KEY to run the chat tests";
