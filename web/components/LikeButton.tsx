"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Heart, UsersRound } from "lucide-react";
import { like, ticket } from "@/app/courses/actions";
import { socketUrl } from "@/lib/socket";
import { courseUrl, loginUrl } from "@/lib/courses";
import { useTask, Alert } from "./Form";

type Counts = { likes: number; enrolled: number };
export function Counters({ id, initial, guest }: { id: string; initial: Counts; guest: boolean }) {
  const router = useRouter();
  const [counts, set] = useState(initial);
  const [online, status] = useState(false);
  const { pending, result, run } = useTask<{ ok?: boolean; error?: string; likes?: number }>();
  useEffect(() => {
    if (guest) return;
    let stopped = false;
    let socket: WebSocket | undefined;
    let retry: ReturnType<typeof setTimeout>;
    let heartbeat: ReturnType<typeof setInterval>;
    let delay = 1000;
    function reconnect() {
      if (stopped) return;
      clearInterval(heartbeat);
      status(false);
      retry = setTimeout(connect, delay);
      delay = Math.min(30000, delay * 2);
    }
    async function connect() {
      try {
        const response = await ticket(id);
        if (stopped) return;
        if (!response.ticket) return reconnect();
        const url = new URL(socketUrl(location.origin));
        url.searchParams.set("ticket", response.ticket);
        const ws = new WebSocket(url);
        socket = ws;
        let pong = true;
        ws.onopen = () => {
          if (stopped) return ws.close();
          delay = 1000;
          status(true);
          // The page reads course and enrollment state over REST after reconnect.
          router.refresh();
          heartbeat = setInterval(() => {
            if (ws.readyState !== WebSocket.OPEN) return;
            if (!pong) return ws.close();
            pong = false;
            ws.send(JSON.stringify({ type: "ping" }));
          }, 20000);
        };
        ws.onclose = reconnect;
        ws.onmessage = event => {
          if (stopped) return;
          let data: { type: string; courseId?: string; likes: number; enrolled: number };
          try { data = JSON.parse(event.data); } catch { return; }
          if (data?.type === "pong") { pong = true; return; }
          if (data?.courseId !== id) return;
          if (data.type === "course.liked" && Number.isInteger(data.likes))
            set(prev => ({ ...prev, likes: data.likes }));
          if (["enrollment.created", "enrollment.deleted"].includes(data.type) && Number.isInteger(data.enrolled))
            set(prev => ({ ...prev, enrolled: data.enrolled }));
          if (data.type === "course.updated" || data.type === "course.deleted") router.refresh();
        };
      } catch { reconnect(); }
    }
    void connect();
    return () => {
      stopped = true;
      clearTimeout(retry);
      clearInterval(heartbeat);
      socket?.close();
    };
  }, [id, guest, router]);

  const heart = <><Heart size={18}/> Лайк <span aria-live="polite">{counts.likes}</span></>;
  return <div>
    <div className="row">
      {guest ? <Link className="btn secondary" href={loginUrl(courseUrl(id))}>{heart}</Link> :
        <button className="btn secondary" disabled={pending}
          onClick={() => run(() => like(id), data => {
            const likes = data.likes;
            if (typeof likes === "number") set(prev => ({...prev, likes: Math.max(prev.likes, likes)}));
          })}>{heart}</button>}
      <span className="row" aria-live="polite"><UsersRound size={18}/>Записано {counts.enrolled}</span>
      {!guest && <small aria-live="polite" className={online ? "online" : ""}>{online ? "● онлайн" : "переподключение…"}</small>}
    </div>
    <Alert text={result?.error}/>
  </div>;
}
