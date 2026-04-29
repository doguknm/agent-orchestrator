"use client";
import { useState } from "react";
import { ProviderApiKeys } from "@/components/settings/ProviderApiKeys";
import { TokenLimits } from "@/components/settings/TokenLimits";
import { TokenHistory } from "@/components/settings/TokenHistory";
import { JobTimeouts } from "@/components/settings/JobTimeouts";
import { UnknownModelsTab } from "@/components/settings/UnknownModelsTab";

const TABS = [
  { id: "api-keys",       label: "Provider API Keys", available: true },
  { id: "token-inspector",label: "Token Inspector",   available: true },
  { id: "job-timeouts",   label: "Job Timeouts",      available: true },
  { id: "unknown-models", label: "Unknown Models",    available: true },
  { id: "general",        label: "General",            available: false },
  { id: "appearance",     label: "Appearance",         available: false },
];

export default function SettingsPage() {
  const [activeTab, setActiveTab] = useState("api-keys");

  return (
    <div className="max-w-6xl mx-auto px-6 py-8 flex gap-8 min-h-[calc(100vh-48px)]">
      {/* Sidebar */}
      <aside className="w-52 shrink-0">
        <h2 className="text-xs font-semibold uppercase tracking-widest text-muted-foreground mb-4 px-3">
          Settings
        </h2>
        <nav className="flex flex-col gap-1">
          {TABS.map((tab) => (
            <button
              key={tab.id}
              onClick={() => tab.available && setActiveTab(tab.id)}
              disabled={!tab.available}
              className={[
                "flex items-center justify-between w-full text-left px-3 py-2 rounded-md text-sm transition-colors",
                tab.available
                  ? activeTab === tab.id
                    ? "bg-accent text-accent-foreground font-medium"
                    : "text-muted-foreground hover:bg-accent/50 hover:text-foreground"
                  : "text-muted-foreground/40 cursor-not-allowed",
              ].join(" ")}
            >
              {tab.label}
              {!tab.available && (
                <span className="text-[10px] font-medium bg-muted text-muted-foreground px-1.5 py-0.5 rounded">
                  Soon
                </span>
              )}
            </button>
          ))}
        </nav>
      </aside>

      {/* Divider */}
      <div className="w-px bg-border shrink-0" />

      {/* Content */}
      <div className="flex-1 min-w-0">
        {activeTab === "api-keys" && <ProviderApiKeys />}
        {activeTab === "token-inspector" && (
          <div className="flex flex-col gap-8">
            <TokenLimits />
            <TokenHistory />
          </div>
        )}
        {activeTab === "job-timeouts" && <JobTimeouts />}
        {activeTab === "unknown-models" && <UnknownModelsTab />}
      </div>
    </div>
  );
}
