import React, { createContext, useContext, useState, useCallback } from "react";

const CartContext = createContext(null);

export function CartProvider({ children }) {
  const [items, setItems] = useState([]);
  const [dismissed, setDismissed] = useState([]);
  const [refreshKey, setRefreshKey] = useState(0);

  const addItem = useCallback((productId, qty = 1) => {
    setItems((prev) => {
      const existing = prev.find((i) => i.productId === productId);
      if (existing) return prev.map((i) => (i.productId === productId ? { ...i, qty: i.qty + qty } : i));
      return [...prev, { productId, qty }];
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

  const addMany = useCallback((productIds) => {
    setItems((prev) => {
      let next = [...prev];
      productIds.forEach((pid) => {
        const existing = next.find((i) => i.productId === pid);
        if (existing) next = next.map((i) => (i.productId === pid ? { ...i, qty: i.qty + 1 } : i));
        else next.push({ productId: pid, qty: 1 });
      });
      return next;
    });
    setRefreshKey((k) => k + 1);
  }, []);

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