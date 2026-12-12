import { useEffect } from "react";

// Reuse the SDK when switching between the sign-in and sign-up routes.
export function useGoogleIdentity(initialize: () => void, cancel: () => void) {
  useEffect(() => {
    const src = "https://accounts.google.com/gsi/client";
    const existing = document.querySelector<HTMLScriptElement>('script[src="' + src + '"]');
    const script = existing ?? document.createElement("script");
    if (script.dataset.loaded) initialize();
    else script.addEventListener("load", initialize);

    if (!existing) {
      script.async = true;
      script.src = src;
      script.onload = () => { script.dataset.loaded = "true"; };
      script.onerror = () => script.remove();
      document.head.appendChild(script);
    }
    return () => {
      script.removeEventListener("load", initialize);
      cancel();
    };
  }, [initialize, cancel]);
}
