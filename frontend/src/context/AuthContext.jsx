
import {
  useCallback,
  useEffect,
  useState,
} from "react";

import { AuthContext } from "./AuthContext.js";
import { apiRequest } from "../lib/api";

const ACCESS_TOKEN_KEY = "stockpilot_access_token";
const REFRESH_TOKEN_KEY = "stockpilot_refresh_token";

// Prevent duplicate refresh requests during React Strict Mode
// development effect checks.
let sessionRestorePromise = null;

function saveTokens(tokenPair) {
  sessionStorage.setItem(
    ACCESS_TOKEN_KEY,
    tokenPair.access_token
  );

  sessionStorage.setItem(
    REFRESH_TOKEN_KEY,
    tokenPair.refresh_token
  );
}

function clearTokens() {
  sessionStorage.removeItem(ACCESS_TOKEN_KEY);
  sessionStorage.removeItem(REFRESH_TOKEN_KEY);
}

function getStoredTokens() {
  return {
    accessToken: sessionStorage.getItem(ACCESS_TOKEN_KEY),
    refreshToken: sessionStorage.getItem(REFRESH_TOKEN_KEY),
  };
}

async function restoreSession() {
  if (!sessionRestorePromise) {
    sessionRestorePromise = (async () => {
      const { refreshToken } = getStoredTokens();

      if (!refreshToken) {
        return null;
      }

      try {
        const tokenPair = await apiRequest("/auth/refresh", {
          method: "POST",
          body: {
            refresh_token: refreshToken,
          },
        });

        saveTokens(tokenPair);

        const user = await apiRequest("/auth/me", {
          token: tokenPair.access_token,
        });

        return {
          user,
          tokens: tokenPair,
        };
      } catch {
        clearTokens();
        return null;
      }
    })().finally(() => {
      sessionRestorePromise = null;
    });
  }

  return sessionRestorePromise;
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [accessToken, setAccessToken] = useState(null);
  const [refreshToken, setRefreshToken] = useState(null);
  const [loading, setLoading] = useState(true);

  const applyTokenPair = useCallback((tokenPair) => {
    saveTokens(tokenPair);

    setAccessToken(tokenPair.access_token);
    setRefreshToken(tokenPair.refresh_token);
  }, []);

  const authenticate = useCallback(
    async (endpoint, credentials) => {
      const tokenPair = await apiRequest(endpoint, {
        method: "POST",
        body: credentials,
      });

      applyTokenPair(tokenPair);

      try {
        const currentUser = await apiRequest("/auth/me", {
          token: tokenPair.access_token,
        });

        setUser(currentUser);

        return currentUser;
      } catch (error) {
        clearTokens();
        setAccessToken(null);
        setRefreshToken(null);
        setUser(null);

        throw error;
      }
    },
    [applyTokenPair]
  );

  const register = useCallback(
    async (registrationData) => {
      return authenticate("/auth/register", registrationData);
    },
    [authenticate]
  );

  const login = useCallback(
    async (credentials) => {
      return authenticate("/auth/login", credentials);
    },
    [authenticate]
  );

  const refreshAccessToken = useCallback(async () => {
    const storedTokens = getStoredTokens();

    const currentRefreshToken =
      storedTokens.refreshToken || refreshToken;

    if (!currentRefreshToken) {
      throw new Error(
        "Your session has expired. Please log in again."
      );
    }

    try {
      const tokenPair = await apiRequest("/auth/refresh", {
        method: "POST",
        body: {
          refresh_token: currentRefreshToken,
        },
      });

      applyTokenPair(tokenPair);

      return tokenPair.access_token;
    } catch (error) {
      clearTokens();
      setAccessToken(null);
      setRefreshToken(null);
      setUser(null);

      throw error;
    }
  }, [applyTokenPair, refreshToken]);

  const logout = useCallback(async () => {
    const storedTokens = getStoredTokens();

    const currentRefreshToken =
      storedTokens.refreshToken || refreshToken;

    try {
      if (currentRefreshToken) {
        await apiRequest("/auth/logout", {
          method: "POST",
          body: {
            refresh_token: currentRefreshToken,
          },
        });
      }
    } finally {
      clearTokens();
      setAccessToken(null);
      setRefreshToken(null);
      setUser(null);
    }
  }, [refreshToken]);

  useEffect(() => {
    let active = true;

    restoreSession().then((session) => {
      if (!active) {
        return;
      }

      if (session) {
        setUser(session.user);
        setAccessToken(session.tokens.access_token);
        setRefreshToken(session.tokens.refresh_token);
      }

      setLoading(false);
    });

    return () => {
      active = false;
    };
  }, []);

  const value = {
    user,
    accessToken,
    refreshToken,
    loading,
    isAuthenticated: Boolean(user && accessToken),
    register,
    login,
    logout,
    refreshAccessToken,
  };

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  );
}
