import { useEffect, useState } from "react";
import { api } from "../services/api";

export function useResource(path, token, revision = 0) {
  const [state, setState] = useState({ data: null, loading: true, error: "" });
  useEffect(() => {
    const request = new AbortController();
    setState({ data: null, loading: true, error: "" });
    api(path, { token, signal: request.signal })
      .then(data => { if (!request.signal.aborted) setState({ data, loading: false, error: "" }); })
      .catch(error => { if (!request.signal.aborted) setState({ data: null, loading: false, error: error.message }); });
    return () => request.abort();
  }, [path, token, revision]);
  return state;
}
