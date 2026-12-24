
import { useCallback, useState } from "react";
import { LoaderCircle } from "lucide-react";

import { useAuth } from "./context/useAuth.js";
import Login from "./pages/Login.jsx";
import Register from "./pages/Register.jsx";
import BusinessSetup from "./pages/BusinessSetup.jsx";
import Dashboard from "./Dashboard.jsx";

function App() {
  const {
  loading,
  isAuthenticated,
} = useAuth();

  const [authMode, setAuthMode] = useState("login");
  const [selectedBusiness, setSelectedBusiness] = useState(null);

  const handleBusinessSelected = useCallback((business) => {
    setSelectedBusiness(business);
  }, []);

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-100">
        <div className="text-center">
          <LoaderCircle
            size={36}
            className="mx-auto animate-spin text-blue-600"
          />
          <p className="mt-4 text-sm text-slate-500">
            Restoring your session...
          </p>
        </div>
      </div>
    );
  }

  if (!isAuthenticated) {
    return authMode === "login" ? (
      <Login
        onSwitchToRegister={() => setAuthMode("register")}
      />
    ) : (
      <Register
        onSwitchToLogin={() => setAuthMode("login")}
      />
    );
  }

  if (!selectedBusiness) {
    return (
      <BusinessSetup
        onBusinessSelected={handleBusinessSelected}
      />
    );
  }

  return <Dashboard business={selectedBusiness} />;
}

export default App;
