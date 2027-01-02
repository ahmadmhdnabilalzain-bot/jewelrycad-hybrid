import "server-only";
import { AGENT_KINDS, PIECE_TYPES, type PieceType } from "./types";

export const offeredKinds = (): PieceType[] =>
  PIECE_TYPES.filter((k) => process.env.ENGINE_AGENT_BUILD === "on" || !AGENT_KINDS.includes(k));
