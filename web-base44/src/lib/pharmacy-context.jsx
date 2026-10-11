import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { usePharmacies } from "@/api/recommender";

// The pharmacy whose data every page shows. There is no login-to-pharmacy
// mapping yet, so the user picks one (PharmacySwitcher) and the choice is kept
// in this browser. Until then, VITE_DEFAULT_PHARMACY_ID or the most active
// pharmacy in the data is used.
const STORAGE_KEY = "rec.pharmacyId";

const PharmacyContext = createContext(null);

function readStoredId() {
  try {
    const value = Number(window.localStorage.getItem(STORAGE_KEY));
    return Number.isInteger(value) && value > 0 ? value : null;
  } catch {
    return null;
  }
}

export function PharmacyProvider({ children }) {
  const envDefault = Number(import.meta.env.VITE_DEFAULT_PHARMACY_ID) || null;
  const [pharmacyId, setPharmacyIdState] = useState(() => readStoredId() ?? envDefault);

  const mostActive = usePharmacies("", 1, { enabled: pharmacyId === null });
  const fallbackId = mostActive.data?.items?.[0]?.id ?? null;

  useEffect(() => {
    if (pharmacyId === null && fallbackId !== null) setPharmacyIdState(fallbackId);
  }, [pharmacyId, fallbackId]);

  const setPharmacyId = useCallback((id) => {
    setPharmacyIdState(id);
    try {
      window.localStorage.setItem(STORAGE_KEY, String(id));
    } catch {
      // Storage unavailable (private mode): the choice lasts for this visit only.
    }
  }, []);

  return (
    <PharmacyContext.Provider value={{ pharmacyId, setPharmacyId }}>
      {children}
    </PharmacyContext.Provider>
  );
}

export function usePharmacyId() {
  const ctx = useContext(PharmacyContext);
  if (!ctx) throw new Error("usePharmacyId must be used within PharmacyProvider");
  return ctx;
}
