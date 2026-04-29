"use client";
import { useEffect, useState } from "react";
import { ProviderInfo } from "./types";
import { getProviders } from "./api";

export function useProviders() {
  const [providers, setProviders] = useState<ProviderInfo[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<Error | null>(null);

  useEffect(() => {
    async function fetchProviders() {
      try {
        setLoading(true);
        const data = await getProviders();
        setProviders(data);
      } catch (e) {
        setError(e as Error);
      } finally {
        setLoading(false);
      }
    }
    fetchProviders();
  }, []);

  return { providers, loading, error };
}
