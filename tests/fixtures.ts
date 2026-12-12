// The chat's model and the e2e agent both use Claude.
export const skip = process.env.ANTHROPIC_API_KEY ? false : "set ANTHROPIC_API_KEY to run the chat tests";

// The chat route streams each step's AI Gateway generation id as message metadata (`data: {...}` lines).
export function generationIds(body: string): string[] {
  const chunks = body
    .split("\n")
    .filter((line) => line.startsWith("data: {"))
    .map((line) => JSON.parse(line.slice("data: ".length)));
  return chunks.findLast((chunk) => chunk.messageMetadata?.generationIds)?.messageMetadata.generationIds ?? [];
}
