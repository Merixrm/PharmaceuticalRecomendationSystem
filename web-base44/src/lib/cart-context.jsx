import React, { createContext, useContext, useEffect, useRef, useState, useCallback } from "react";
import { usePharmacyId } from "@/lib/pharmacy-context";

const CartContext = createContext(null);

// Cart items keep a snapshot of the product (name, price, ...) because products
// come from the API and are not available from a local list.
export function CartProvider({ children }) {
  const [items, setItems] = useState([]);
  const [dismissed, setDismissed] = useState([]);
  const [refreshKey, setRefreshKey] = useState(0);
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

  // A cart belongs to one pharmacy: start empty when the active pharmacy changes.
  const previousPharmacy = useRef(pharmacyId);
  useEffect(() => {
    if (previousPharmacy.current !== null && previousPharmacy.current !== pharmacyId) {
      setItems([]);
      setDismissed([]);
    }
    previousPharmacy.current = pharmacyId;
  }, [pharmacyId]);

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
