import { createContext, useContext, useEffect, useState } from "react";
import { api } from "../services/api";

const Context = createContext(null);
const storageKey = "traffic-token";

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => sessionStorage.getItem(storageKey));
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(Boolean(token));

  function signOut() {
    sessionStorage.removeItem(storageKey);
    setToken(null);
    setUser(null);
  }

  function establish(accessToken, account) {
    sessionStorage.setItem(storageKey, accessToken);
    setUser(account);
    setToken(accessToken);
  }

  useEffect(() => {
    window.addEventListener("traffic:session-expired", signOut);
    return () => window.removeEventListener("traffic:session-expired", signOut);
  }, []);

  useEffect(() => {
    if (!token) {
      setLoading(false);
      return;
    }
    const request = new AbortController();
    api("/users/me", { token, signal: request.signal })
      .then(account => { if (!request.signal.aborted) setUser(account); })
      .catch(() => { if (!request.signal.aborted) signOut(); })
      .finally(() => { if (!request.signal.aborted) setLoading(false); });
    return () => request.abort();
  }, [token]);

  return <Context.Provider value={{ token, user, loading, signOut, establish, setUser }}>{children}</Context.Provider>;
}

export const useAuth = () => useContext(Context);
