import React, { createContext, useContext, useEffect, useRef, useState, useCallback } from "react";
import { recApi } from "@/api/recommender";
import { usePharmacyId } from "@/lib/pharmacy-context";

const CartContext = createContext(null);

// Saving waits this long after the last change, so quick clicks make one request.
const SAVE_DELAY_MS = 400;

// Cart items keep a snapshot of the product (name, price, ...) because products
// come from the API and are not available from a local list. Each pharmacy's
// cart is kept by the API (GET/PUT /pharmacies/{id}/cart), so it survives page
// reloads and restarts: it is loaded when the pharmacy is chosen and saved
// after every change.
export function CartProvider({ children }) {
  const [items, setItems] = useState([]);
  const [dismissed, setDismissed] = useState([]);
  const [refreshKey, setRefreshKey] = useState(0);
  // The pharmacy whose saved cart is loaded into items; null while loading or
  // when it could not be loaded (then changes are not saved, so a cart on the
  // server is never overwritten by an empty one).
  const [syncedPharmacy, setSyncedPharmacy] = useState(null);
  const { pharmacyId } = usePharmacyId();

  const addItem = useCallback((product, qty = 1) => {
    setItems((prev) => {
      const existing = prev.find((i) => i.productId === product.id);
      if (existing) return prev.map((i) => (i.productId === product.id ? { ...i, qty: i.qty + qty } : i));
      return [...prev, { productId: product.id, qty, product }];
    });
    setRefreshKey((k) => k + 1);
  }, []);

  const removeItem = useCallback((productId) => {
    setItems((prev) => prev.filter((i) => i.productId !== productId));
    setRefreshKey((k) => k + 1);
  }, []);

  const setQty = useCallback((productId, qty) => {
    if (qty <= 0) {
      setItems((prev) => prev.filter((i) => i.productId !== productId));
    } else {
      setItems((prev) => prev.map((i) => (i.productId === productId ? { ...i, qty } : i)));
    }
    setRefreshKey((k) => k + 1);
  }, []);

  const clear = useCallback(() => {
    setItems([]);
    setRefreshKey((k) => k + 1);
  }, []);

  const dismissSuggestion = useCallback((id) => {
    setDismissed((prev) => [...prev, id]);
  }, []);

  const addMany = useCallback((products) => {
    setItems((prev) => {
      let next = [...prev];
      products.forEach((product) => {
        const existing = next.find((i) => i.productId === product.id);
        if (existing) next = next.map((i) => (i.productId === product.id ? { ...i, qty: i.qty + 1 } : i));
        else next.push({ productId: product.id, qty: 1, product });
      });
      return next;
    });
    setRefreshKey((k) => k + 1);
  }, []);

  // A change not saved yet: { pharmacy, items }. Sent at once when the
  // pharmacy changes or the page is reloaded or closed.
  const pending = useRef(null);
  const flushPending = useCallback((keepalive) => {
    if (!pending.current) return;
    const { pharmacy, items: unsaved } = pending.current;
    pending.current = null;
    recApi.saveCart(pharmacy, unsaved, keepalive).catch(() => {});
  }, []);

  // A cart belongs to one pharmacy: load that pharmacy's saved cart when it is chosen.
  useEffect(() => {
    flushPending(false);
    setItems([]);
    setDismissed([]);
    setSyncedPharmacy(null);
    if (pharmacyId === null) return undefined;
    let cancelled = false;
    recApi.cart(pharmacyId)
      .then((cart) => {
        if (cancelled) return;
        setItems(Array.isArray(cart.items) ? cart.items : []);
        setSyncedPharmacy(pharmacyId);
        setRefreshKey((k) => k + 1);
      })
      .catch(() => {
        // The API is not reachable: the cart works for this visit only.
      });
    return () => {
      cancelled = true;
    };
  }, [pharmacyId, flushPending]);

  // Save the cart shortly after each change (only once it was loaded).
  useEffect(() => {
    if (syncedPharmacy === null || syncedPharmacy !== pharmacyId) return undefined;
    pending.current = { pharmacy: syncedPharmacy, items };
    const timer = setTimeout(() => {
      pending.current = null;
      recApi.saveCart(syncedPharmacy, items).catch(() => {
        // Not saved this time; the next change saves the whole cart again.
      });
    }, SAVE_DELAY_MS);
    return () => clearTimeout(timer);
  }, [items, syncedPharmacy, pharmacyId]);

  useEffect(() => {
    const flush = () => flushPending(true);
    window.addEventListener("pagehide", flush);
    return () => window.removeEventListener("pagehide", flush);
  }, [flushPending]);

  const count = items.reduce((s, i) => s + i.qty, 0);

  return (
    <CartContext.Provider value={{ items, addItem, removeItem, setQty, clear, count, dismissed, dismissSuggestion, addMany, refreshKey }}>
      {children}
    </CartContext.Provider>
  );
}

export function useCart() {
  const ctx = useContext(CartContext);
  if (!ctx) throw new Error("useCart must be used within CartProvider");
  return ctx;
}
