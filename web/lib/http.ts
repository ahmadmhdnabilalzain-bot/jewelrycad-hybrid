// What every API route shares: one way to refuse a request, one way to answer when something breaks.
import "server-only";
import { logError } from "./log";

/** A request we turn down on purpose. The message is written for the customer. */
export class Refusal extends Error {
  constructor(message: string, readonly status = 409) {
    super(message);
  }
}

export const jsonError = (message: string, status = 400) => Response.json({ error: message }, { status });

type Context<P> = { params: Promise<P> };

/** Wraps a route: a Refusal becomes its message, anything else is logged and becomes one plain sentence. */
export function route<P = Record<string, never>>(name: string, handler: (req: Request, params: P) => Promise<Response>) {
  return async (req: Request, ctx: Context<P>): Promise<Response> => {
    try {
      return await handler(req, await ctx.params);
    } catch (e) {
      if (e instanceof Refusal) return jsonError(e.message, e.status);
      logError("request_error", e, { route: name });
      return jsonError("We hit a snag on our side. Please try again in a minute.", 500);
    }
  };
}

export const readBody = async (req: Request): Promise<Record<string, unknown>> => {
  const body: unknown = await req.json().catch(() => null); // no body and a broken body are both "nothing sent"
  return body && typeof body === "object" && !Array.isArray(body) ? (body as Record<string, unknown>) : {};
};

export async function readForm(req: Request, refusal: string): Promise<FormData> {
  try {
    return await req.formData();
  } catch {
    throw new Refusal(refusal, 400);
  }
}
