/**
 * Brands inside the selected workspace (agencies). The chosen brand is kept per
 * workspace in localStorage and sent with every request as X-AMY-Brand, so agents
 * write in that brand's voice and colours. "All brands" sends no header.
 */

import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import { setApiBrand } from "../services/api/client";
import { listBrands } from "../services/api/team";
import type { Brand } from "../types/team";

interface BrandValue {
  brands: Brand[];
  brand: Brand | null;
  selectBrand: (id: string | null) => void;
  reload: () => Promise<void>;
  /** False while a stored brand is being looked up (pages wait, so no request goes out without it). */
  ready: boolean;
}

const BrandContext = createContext<BrandValue>({
  brands: [],
  brand: null,
  selectBrand: () => {},
  reload: async () => {},
  ready: true,
});

const key = (workspaceId: string) => `amy.brand.${workspaceId}`;

function stored(workspaceId: string): string | null {
  try {
    return window.localStorage.getItem(key(workspaceId));
  } catch {
    return null;
  }
}

export function BrandProvider({ workspaceId, children }: { workspaceId: string | null; children: ReactNode }) {
  const [brands, setBrands] = useState<Brand[]>([]);
  const [brandId, setBrandId] = useState<string | null>(() => (workspaceId ? stored(workspaceId) : null));
  const [loaded, setLoaded] = useState(false);
  const brand = brands.find((b) => b.id === brandId) ?? null;
  const ready = loaded || !brandId;

  // Before children render requests (same pattern as the workspace header).
  setApiBrand(brand?.id ?? null);

  const reload = useCallback(async () => {
    if (!workspaceId) return;
    try {
      setBrands(await listBrands());
    } catch {
      setBrands([]);
    } finally {
      setLoaded(true);
    }
  }, [workspaceId]);

  useEffect(() => {
    void reload();
    return () => setApiBrand(null);
  }, [reload]);

  const selectBrand = useCallback(
    (id: string | null) => {
      if (!workspaceId) return;
      try {
        if (id) window.localStorage.setItem(key(workspaceId), id);
        else window.localStorage.removeItem(key(workspaceId));
      } catch {
        // storage unavailable: keep it for this session only
      }
      setApiBrand(id);
      setBrandId(id);
    },
    [workspaceId]
  );

  const value = useMemo(
    () => ({ brands, brand, selectBrand, reload, ready }),
    [brands, brand, selectBrand, reload, ready]
  );
  return <BrandContext.Provider value={value}>{children}</BrandContext.Provider>;
}

export const useBrand = () => useContext(BrandContext);
