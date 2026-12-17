import {
  BrainCircuit,
  Building2,
  Image,
  KeyRound,
  Mail,
  Settings2,
  SlidersHorizontal,
} from "lucide-react";
import type {
  IInstance,
  IInstanceAdmin,
  IInstanceConfiguration,
} from "@plane/types";

export interface AdminClient {
  getInstanceAdmins(): Promise<IInstanceAdmin[]>;
  getInstanceConfigurations(): Promise<IInstanceConfiguration[]>;
  updateInstanceConfigurations(
    changes: Record<string, string>,
  ): Promise<IInstanceConfiguration[]>;
  updateInstanceInfo(changes: Partial<IInstance>): Promise<IInstance>;
  checkSMTP(): Promise<void>;
}

export const pages = [
  { id: "", title: "General", icon: Settings2 },
  { id: "email", title: "Email", icon: Mail },
  { id: "authorization", title: "Sign-in and OAuth", icon: KeyRound },
  { id: "workspaces", title: "Workspaces", icon: Building2 },
  { id: "ai", title: "Artificial intelligence", icon: BrainCircuit },
  { id: "image", title: "Images", icon: Image },
  { id: "environment", title: "Environment", icon: SlidersHorizontal },
] as const;

export type Section = (typeof pages)[number]["id"];

export type Field = {
  key: string;
  label: string;
  help?: string;
  type?: "switch" | "policy" | "addresses" | "port";
};

export const groups: Record<
  Exclude<Section, "">,
  { heading: string; help: string; fields: Field[] }[]
> = {
  email: [
    {
      heading: "Outgoing mail",
      help: "Invitations, notifications and password resets use this SMTP server. Leave both credentials empty for a trusted relay.",
      fields: [
        {
          key: "EMAIL_HOST",
          label: "SMTP host",
          help: "Use a hostname without a port.",
        },
        { key: "EMAIL_PORT", label: "SMTP port", type: "port" },
        {
          key: "EMAIL_USE_TLS",
          label: "Use STARTTLS",
          type: "switch",
          help: "Usually port 587. Implicit TLS on port 465 is not supported.",
        },
        {
          key: "EMAIL_FROM",
          label: "Sender address",
          help: "For example, Support <help@example.org>",
        },
        { key: "EMAIL_HOST_USER", label: "Username" },
        {
          key: "EMAIL_HOST_PASSWORD",
          label: "SMTP password",
          help: "Enter it again when changing the server, port, username or TLS.",
        },
      ],
    },
  ],
  authorization: [
    {
      heading: "Account access",
      help: "Existing accounts can still sign in when registration is restricted.",
      fields: [
        {
          key: "ENABLE_SIGNUP",
          label: "Allow sign-up without an invitation",
          type: "switch",
        },
        {
          key: "ENABLE_MAGIC_LINK_LOGIN",
          label: "Allow email sign-in codes",
          type: "switch",
          help: "Save a working SMTP connection first.",
        },
      ],
    },
    {
      heading: "Google",
      help: "Register this site's origin with Google Identity Services. Clear the client ID to disable Google login on the web.",
      fields: [{ key: "GOOGLE_CLIENT_ID", label: "Google client ID" }],
    },
    {
      heading: "GitHub",
      help: "Register the callback URL below in your GitHub OAuth app. Set or clear the client ID and secret together.",
      fields: [
        { key: "GITHUB_CLIENT_ID", label: "GitHub client ID" },
        { key: "GITHUB_CLIENT_SECRET", label: "GitHub client secret" },
      ],
    },
  ],
  workspaces: [
    {
      heading: "Workspace creation",
      help: "Instance admins can always create workspaces. This policy does not change access to existing workspaces.",
      fields: [
        {
          key: "WORKSPACE_CREATION",
          label: "Who can create workspaces?",
          type: "policy",
        },
        {
          key: "WORKSPACE_CREATION_ALLOWLIST",
          label: "Allowed email addresses",
          type: "addresses",
          help: "Enter one address per line. Each account must verify its email before creating a workspace.",
        },
      ],
    },
  ],
  ai: [
    {
      heading: "OpenAI",
      help: "These credentials apply to all workspaces on the instance.",
      fields: [
        { key: "OPENAI_API_KEY", label: "OpenAI API key" },
        { key: "GPT_ENGINE", label: "Model" },
      ],
    },
  ],
  image: [
    {
      heading: "Unsplash",
      help: "Allow users to search for images in Unsplash.",
      fields: [{ key: "UNSPLASH_ACCESS_KEY", label: "Unsplash access key" }],
    },
  ],
  environment: [
    {
      heading: "Integration variables",
      help: "These settings override the startup values. SMTP, web OAuth, AI and image settings are in their own sections.",
      fields: [
        { key: "GITHUB_APP_NAME", label: "GitHub app name" },
        { key: "SLACK_CLIENT_ID", label: "Slack client ID" },
      ],
    },
    {
      heading: "Google mobile clients",
      help: "Enter the OAuth client IDs for mobile sign-in. Leave them blank if you only use the web app.",
      fields: [
        { key: "GOOGLE_SERVER_CLIENT_ID", label: "Google server client ID" },
        { key: "GOOGLE_IOS_CLIENT_ID", label: "Google iOS client ID" },
      ],
    },
  ],
};
