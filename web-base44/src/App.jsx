import { Toaster } from "@/components/ui/toaster";
import { QueryClientProvider } from "@tanstack/react-query";
import { queryClientInstance } from "@/lib/query-client";
import { BrowserRouter as Router, Route, Routes, Navigate } from "react-router-dom";
import { AuthProvider, useAuth } from "@/lib/AuthContext";
import { CartProvider } from "@/lib/cart-context";
import { PharmacyProvider } from "@/lib/pharmacy-context";
import UserNotRegisteredError from "@/components/UserNotRegisteredError";
import ScrollToTop from "@/components/ScrollToTop";
import ProtectedRoute from "@/components/ProtectedRoute";
import PharmacyLayout from "@/components/pharmacy/PharmacyLayout";

import Login from "@/pages/Login";
import Register from "@/pages/Register";
import ForgotPassword from "@/pages/ForgotPassword";
import ResetPassword from "@/pages/ResetPassword";

import Dashboard from "@/pages/pharmacy/Dashboard";
import Suggestions from "@/pages/pharmacy/Suggestions";
import NewOrder from "@/pages/pharmacy/NewOrder";
import ReorderReminders from "@/pages/pharmacy/ReorderReminders";
import PharmacyProducts from "@/pages/pharmacy/PharmacyProducts";
import PurchaseHistory from "@/pages/pharmacy/PurchaseHistory";
import NearbyTrends from "@/pages/pharmacy/NearbyTrends";
import Profile from "@/pages/pharmacy/Profile";

import KnowledgeGraph from "@/pages/KnowledgeGraph";
import PageNotFound from "@/lib/PageNotFound";

const AuthenticatedApp = () => {
  const { isLoadingAuth, isLoadingPublicSettings, authError, navigateToLogin } = useAuth();

  if (isLoadingPublicSettings || isLoadingAuth) {
    return (
      <div className="fixed inset-0 flex items-center justify-center">
        <div className="w-8 h-8 border-4 border-slate-200 border-t-slate-800 rounded-full animate-spin"></div>
      </div>
    );
  }

  if (authError) {
    if (authError.type === "user_not_registered") return <UserNotRegisteredError />;
    if (authError.type === "auth_required") {
      navigateToLogin();
      return null;
    }
  }

  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />
      <Route path="/forgot-password" element={<ForgotPassword />} />
      <Route path="/reset-password" element={<ResetPassword />} />

      <Route element={<ProtectedRoute unauthenticatedElement={<Navigate to="/login" replace />} />}>
        <Route element={<PharmacyLayout />}>
          <Route path="/" element={<Dashboard />} />
          <Route path="/suggestions" element={<Suggestions />} />
          <Route path="/new-order" element={<NewOrder />} />
          <Route path="/reorder" element={<ReorderReminders />} />
          <Route path="/products" element={<PharmacyProducts />} />
          <Route path="/history" element={<PurchaseHistory />} />
          <Route path="/trends" element={<NearbyTrends />} />
          <Route path="/knowledge-graph" element={<KnowledgeGraph />} />
          <Route path="/profile" element={<Profile />} />
        </Route>
      </Route>

      <Route path="*" element={<PageNotFound />} />
    </Routes>
  );
};

function App() {
  return (
    <AuthProvider>
      <QueryClientProvider client={queryClientInstance}>
        <PharmacyProvider>
          <CartProvider>
            <Router>
              <ScrollToTop />
              <AuthenticatedApp />
            </Router>
            <Toaster />
          </CartProvider>
        </PharmacyProvider>
      </QueryClientProvider>
    </AuthProvider>
  );
}

export default App;