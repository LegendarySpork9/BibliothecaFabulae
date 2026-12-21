import client from "./client";

import type { GPUConfig, GPUHealthResult, GPUJobQueueEntry } from "../types";

export async function getGPUConfig(): Promise<GPUConfig> {
  const response = await client.get("/gpu/config");
  return response.data;
}

export async function updateGPUConfig(data: {
  mode?: string;
  worker_url?: string;
  api_key?: string;
}): Promise<GPUConfig> {
  const response = await client.patch("/gpu/config", data);
  return response.data;
}

export async function checkGPUHealth(): Promise<GPUHealthResult> {
  const response = await client.post("/gpu/health-check");
  return response.data;
}

export async function getGPUQueue(): Promise<GPUJobQueueEntry[]> {
  const response = await client.get("/gpu/queue");
  return response.data;
}

export async function processGPUQueue(): Promise<{
  message: string;
  pending_count: number;
}> {
  const response = await client.post("/gpu/queue/process");
  return response.data;
}
