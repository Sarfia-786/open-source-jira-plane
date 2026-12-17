import type { IGptResponse } from "@plane/types";
import { APIService } from "services/api.service";
import { API_BASE_URL } from "helpers/common.helper";

export const AI_PROVIDERS = { openai: "OpenAI", anthropic: "Anthropic", gemini: "Gemini" };
export type AIProvider = keyof typeof AI_PROVIDERS;
type Configuration = { provider: AIProvider; model: string };
export type AssistantConfiguration = Configuration & { source: "personal" | "workspace" | "instance" };
export type ProviderSettings = {
  configuration: Configuration | null;
  defaults: Record<AIProvider, string>;
};

export const settingsPath = (workspaceSlug?: string) =>
  workspaceSlug ? `/api/workspaces/${workspaceSlug}/ai-provider/` : "/api/users/me/ai-provider/";

const assistantPath = (workspaceSlug: string, projectId: string) =>
  `/api/workspaces/${workspaceSlug}/projects/${projectId}/ai-assistant/`;

export class AIService extends APIService {
  constructor() {
    super(API_BASE_URL);
  }

  async settings(workspaceSlug?: string): Promise<ProviderSettings> {
    return (await this.get(settingsPath(workspaceSlug))).data;
  }

  async saveSettings(data: Configuration & { api_key: string }, workspaceSlug?: string): Promise<ProviderSettings> {
    return (await this.put(settingsPath(workspaceSlug), data)).data;
  }

  async removeSettings(workspaceSlug?: string): Promise<void> {
    await this.delete(settingsPath(workspaceSlug));
  }

  async assistant(workspaceSlug: string, projectId: string): Promise<AssistantConfiguration | null> {
    return (await this.get(assistantPath(workspaceSlug, projectId))).data.configuration;
  }

  async generate(
    workspaceSlug: string,
    projectId: string,
    data: { prompt: string; task: string; expected: AssistantConfiguration }
  ): Promise<IGptResponse> {
    return (await this.post(assistantPath(workspaceSlug, projectId), data)).data;
  }
}

export const aiService = new AIService();
