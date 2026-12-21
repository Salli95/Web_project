"use server";

import { api, ApiError } from "@/lib/api";
import { action } from "@/lib/dal";
import { validSlug } from "@/lib/courses";

type Hit = { courseId: string; title?: string; reason?: string; score?: number };
export type Answer = { answer?: string; hits: Hit[]; mode?: string };
export type Mode = "recommend" | "ask" | "search";

export async function ask(mode: Mode, input: string) {
  return action<Answer>("/assistant", "any", async () => {
    if (typeof input !== "string" || !["recommend","ask","search"].includes(mode)) throw new ApiError(422);
    const text = input.trim();
    const length = [...text].length;
    if (length < (mode === "search" ? 2 : 3) || length > (mode === "search" ? 200 : 500)) throw new ApiError(422);
    let hits: Hit[], answer: string | undefined, engine: string | undefined;
    if (mode === "search") {
      const data = await api<Hit[] | { results: Hit[] }>("/search?" + new URLSearchParams({q: text, limit: "5"}));
      hits = Array.isArray(data) ? data : data.results;
    } else if (mode === "recommend") {
      const data = await api<{ recommendations: Hit[]; mode: string }>("/ai/recommend", {
        method: "POST", body: JSON.stringify({ interests: text }),
      });
      hits = data.recommendations;
      engine = data.mode;
    } else {
      const data = await api<{ answer: string; sources: Hit[]; mode: string }>("/ai/ask", {
        method: "POST", body: JSON.stringify({ question: text }),
      });
      answer = data.answer;
      hits = data.sources;
      engine = data.mode;
    }
    if (!Array.isArray(hits)) throw new ApiError(502);
    return { answer, hits: hits.filter(hit => validSlug(hit.courseId)), mode: engine };
  });
}
