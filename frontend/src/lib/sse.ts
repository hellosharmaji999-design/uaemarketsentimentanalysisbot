import { API_BASE } from "./api";

export type StreamEvent = {
  stage: string;
  event_type: string;
  payload: Record<string, unknown>;
  ts: string;
};

export type StreamHandlers = {
  onEvent?: (ev: StreamEvent) => void;
  onComplete?: () => void;
  onError?: (err: Error) => void;
};

const TERMINAL = new Set(["pipeline_complete", "pipeline_failed", "stream_timeout"]);

/** Subscribe to a run's SSE feed. Returns a close() handle. */
export function streamRun(runId: string, handlers: StreamHandlers): () => void {
  const url = `${API_BASE}/api/runs/${runId}/stream`;
  const es = new EventSource(url);

  const dispatch = (msg: MessageEvent) => {
    try {
      const data = JSON.parse(msg.data) as StreamEvent;
      handlers.onEvent?.(data);
      if (TERMINAL.has(data.event_type)) {
        es.close();
        if (data.event_type === "pipeline_failed") {
          handlers.onError?.(
            new Error(
              String(
                (data.payload as { error?: unknown })?.error ?? "pipeline failed",
              ),
            ),
          );
        } else {
          handlers.onComplete?.();
        }
      }
    } catch (e) {
      handlers.onError?.(e instanceof Error ? e : new Error(String(e)));
    }
  };

  // sse-starlette emits each row with the event_type as the SSE event name
  // (e.g. "stage_complete", "pipeline_complete"). Listen broadly:
  for (const ev of [
    "pipeline_started",
    "stage_started",
    "stage_complete",
    "stage_failed",
    "critic_response",
    "pipeline_complete",
    "pipeline_failed",
    "stream_timeout",
    "heartbeat",
    "message",
  ]) {
    es.addEventListener(ev, dispatch as EventListener);
  }

  es.onerror = () => {
    es.close();
    handlers.onError?.(new Error("SSE connection error"));
  };

  return () => es.close();
}
