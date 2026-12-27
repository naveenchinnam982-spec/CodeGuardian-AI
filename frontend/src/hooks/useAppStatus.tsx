import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { api } from '../services/api';
import type { AIStatusResponse, HealthResponse } from '../types/api';

interface AppStatusContextValue {
  aiStatus: AIStatusResponse | null;
  health: HealthResponse | null;
  backendReachable: boolean;
  storeSourceDefault: boolean;
  setStoreSourceDefault: (val: boolean) => void;
  refreshStatus: () => Promise<void>;
}

const AppStatusContext = createContext<AppStatusContextValue>({
  aiStatus: null,
  health: null,
  backendReachable: false,
  storeSourceDefault: false,
  setStoreSourceDefault: () => {},
  refreshStatus: async () => {},
});

export function AppStatusProvider({ children }: { children: React.ReactNode }) {
  const [aiStatus, setAiStatus] = useState<AIStatusResponse | null>(null);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [backendReachable, setBackendReachable] = useState(true);
  const [storeSourceDefault, setStoreSourceDefaultState] = useState<boolean>(() => {
    try {
      return localStorage.getItem('cg_store_source') === 'true';
    } catch {
      return false;
    }
  });

  const setStoreSourceDefault = useCallback((val: boolean) => {
    setStoreSourceDefaultState(val);
    try {
      localStorage.setItem('cg_store_source', String(val));
    } catch {
      // ignore storage errors
    }
  }, []);

  const refreshStatus = useCallback(async () => {
    try {
      const [h, ai] = await Promise.all([api.health(), api.aiStatus()]);
      setHealth(h);
      setAiStatus(ai);
      setBackendReachable(true);
    } catch {
      setBackendReachable(false);
    }
  }, []);

  useEffect(() => {
    refreshStatus();
  }, [refreshStatus]);

  return (
    <AppStatusContext.Provider
      value={{
        aiStatus,
        health,
        backendReachable,
        storeSourceDefault,
        setStoreSourceDefault,
        refreshStatus,
      }}
    >
      {children}
    </AppStatusContext.Provider>
  );
}

export function useAppStatus() {
  return useContext(AppStatusContext);
}
